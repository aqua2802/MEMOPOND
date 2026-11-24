/* Drop My Info 모델하우스 동작 v3 (해시 라우팅 · 더미 데이터)
   아이콘은 icons.js의 선 아이콘만 사용한다. 이모지 금지. */
(function () {
  'use strict';
  const D = window.DMI, ICONS = window.DMI_ICONS;
  const API = window.DMI_API || null;   // app/web 에서만 존재(실제 백엔드). 프로토타입은 null → 시뮬레이션
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => Array.from(el.querySelectorAll(s));
  const main = $('#main');
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const state = {
    items: D.items.map(i => ({ ...i, guard: i.guard || [], deadlines: (i.deadlines || []).map(d => ({ ...d })), edited: i.edited || [], notes: (i.notes || []).map(n => ({ ...n })) })),
    tasks: D.tasks.map(t => ({ ...t })),
    docs: D.docs.map(d => ({ ...d, sources: d.sources.slice() })),
    queue: D.queue || [
      { id: 'q0', name: 'MIS 3조 단톡.png', kind: 'kakao', stage: 4, state: 'done', itemId: 'i01', guard: '전화번호', at: '2026-11-23T13:58' },
      { id: 'q1', name: '노션 Export.zip', kind: 'notion', stage: 4, state: 'done', itemId: 'n2', at: '2026-11-23T13:40' },
      { id: 'q2', name: '스캔본_흐림.jpg', kind: 'photo', stage: 1, state: 'fail', error: '글자를 읽지 못했어요(해상도 낮음)', at: '2026-11-23T13:30' }
    ],
    fts: null,
    aiWait: false, vaultOpen: false, vaultTimer: null, pin: '',
    lib: { type: 'all', cat: 'all', course: 'all', sort: 'new', view: 'grid' },
    sel: new Set(), docMode: 'edit', notionStep: 1, studyWeek: null, seq: 100
  };

  /* ---------- 아이콘 ---------- */
  const FILLS = window.DMI_ICON_FILLS || {};
  const ic = (name, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${FILLS[name] ? `<path class="f" d="${FILLS[name]}"/>` : ''}<path d="${ICONS[name] || ICONS.doc}"/></svg>`;

  /* ---------- 도우미 ---------- */
  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const reEsc = s => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const cat = id => D.categories.find(c => c.id === id) || { name: '미분류', color: '#A8968A' };
  const course = id => D.courses.find(c => c.id === id);
  const item = id => state.items.find(i => i.id === id);
  const days = ['일', '월', '화', '수', '목', '금', '토'];
  const fmtDate = (iso, t) => { const d = new Date(iso); let s = `${d.getMonth() + 1}/${d.getDate()}`; if (t) s += ` ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; return s; };
  const fmtDue = iso => { const d = new Date(iso); const t = `${d.getHours()}:${String(d.getMinutes()).padStart(2, '0')}`; return `${d.getMonth() + 1}/${d.getDate()}(${days[d.getDay()]})${t === '23:59' ? '' : ' ' + t}`; };
  const dday = iso => Math.ceil((new Date(new Date(iso).toDateString()) - new Date(D.TODAY.toDateString())) / 86400000);
  const ddTxt = n => n === 0 ? 'D-day' : n > 0 ? `D-${n}` : `D+${-n}`;
  let toastT;
  const toast = (msg, icon = 'check') => { const t = $('#toast'); t.innerHTML = `${ic(icon, 'sm')}${esc(msg)}`; t.classList.add('show'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 2200); };
  const hueOf = hex => { const r = parseInt(hex.slice(1, 3), 16) / 255, g = parseInt(hex.slice(3, 5), 16) / 255, b = parseInt(hex.slice(5, 7), 16) / 255; const mx = Math.max(r, g, b), mn = Math.min(r, g, b); if (mx === mn) return -1; const h = mx === r ? (g - b) / (mx - mn) : mx === g ? 2 + (b - r) / (mx - mn) : 4 + (r - g) / (mx - mn); return (h * 60 + 360) % 360; };
  const isBlue = it => (it.colors || []).some(c => { const h = hueOf(c); return h >= 195 && h <= 255; }) || it.tags.some(t => /파란|남색/.test(t));
  const KIND = { kakao: ['chat', '카톡 스샷'], insta: ['frame', '인스타'], shot: ['shot', '스크린샷'], photo: ['photo', '사진'], pdf: ['doc', 'PDF'], docx: ['doc', 'Word'], xlsx: ['sheet', 'Excel'], csv: ['sheet', 'CSV'], gsheet: ['sheet', '구글 시트'], gdoc: ['doc', '구글 문서'], text: ['text', '텍스트'], url: ['link', '웹 링크'], youtube: ['play', '유튜브'], notion: ['import', '노션'], mydoc: ['mydoc', '내 문서'] };
  const kindIcon = k => (KIND[k] || ['doc'])[0];
  const kindLabel = k => (KIND[k] || ['', k])[1];
  const kindGroup = k => ({ kakao: 'shot', insta: 'shot', shot: 'shot', photo: 'shot', url: 'link', youtube: 'link', notion: 'notion', mydoc: 'mydoc' }[k] || 'doc');
  const guardCount = it => it.guard.reduce((a, f) => a + f[1], 0);
  const seeded = str => { let h = 2166136261; for (const ch of str) { h ^= ch.charCodeAt(0); h = Math.imul(h, 16777619); } return () => { h ^= h << 13; h ^= h >>> 17; h ^= h << 5; return ((h >>> 0) % 10000) / 10000; }; };

  /* ---------- 배지 ---------- */
  const bGuard = it => guardCount(it) ? `<span class="badge guard" title="AI로 보내기 전에 가림">${ic('shield')}${it.guard.map(f => f[0]).join('·')}</span>` : '';
  const bCourse = (cid, w) => { const c = course(cid); return c ? `<span class="badge course" style="background:${c.color}">${c.short}${w ? ' ' + w + '주' : ''}</span>` : ''; };
  const bDeadline = it => { const d = it.deadlines.filter(x => x.status !== 'dismissed' && dday(x.at) >= 0).sort((a, b) => a.at.localeCompare(b.at))[0]; if (!d) return ''; const n = dday(d.at); return `<span class="badge ${n <= 7 ? 'warn' : ''}">${ic(D.DL[d.kind][0])}${ddTxt(n)}</span>`; };

  /* ---------- 썸네일 ---------- */
  function thumb(it, extra = '') {
    const k = it.kind;
    if (it.imgUrl) return `<div class="th ${extra}" style="background:#000 url('${it.imgUrl}') center/cover"></div>`;
    if (it.status === 'ai_wait' || it.status === 'queued') return `<div class="th th-pending ${extra}"></div>`;
    if (k === 'kakao') return `<div class="th th-kakao ${extra}"><span class="room">${esc(it.chat ? it.chat.room : '단톡방')}</span><i class="b"></i><i class="b w2"></i><i class="b me"></i><i class="b"></i></div>`;
    if (k === 'insta') { const [a, b] = it.colors || ['#556', '#ccd']; return `<div class="th th-insta ${extra}" style="background:linear-gradient(160deg, ${b}, ${a})"><span class="ig">${ic('frame', 'sm')}</span><span class="box" style="background:${a}">Aa</span></div>`; }
    if (k === 'pdf' || k === 'docx' || k === 'gdoc') { const c = { pdf: '#C2453F', docx: '#3B5FC4', gdoc: '#3B7FD4' }[k]; return `<div class="th th-page ${extra}"><div class="pg"><i></i><i></i><i></i><i></i><i></i><i></i><span class="ft" style="background:${c}">${k === 'gdoc' ? 'DOC' : k.toUpperCase()}</span></div></div>`; }
    if (k === 'youtube') return `<div class="th th-yt ${extra}"><span class="play"></span><span class="bar"></span></div>`;
    if (k === 'xlsx' || k === 'csv' || k === 'gsheet') return `<div class="th th-sheet ${extra}" style="--sheet:${k === 'gsheet' ? '#2E8B57' : '#2F6B47'}">${'<i class="h"></i>'.repeat(5)}${'<i></i>'.repeat(25)}</div>`;
    if (k === 'url') return `<div class="th th-web ${extra}"><div class="chrome"><b></b><b></b><b></b></div><div class="c"><i class="h"></i><div class="img"></div><i></i><i style="width:70%"></i></div></div>`;
    if (k === 'text') return `<div class="th th-note ${extra}">${esc((it.blocks && it.blocks[0] ? it.blocks[0][1] : it.title).slice(0, 48))}</div>`;
    if (k === 'notion') return `<div class="th th-notion ${extra}">${ic('import')}<i style="width:80%"></i><i></i><i style="width:60%"></i></div>`;
    if (k === 'mydoc') return `<div class="th th-icon ${extra}">${ic('mydoc', 'xl')}</div>`;
    if (it.look === 'board') return `<div class="th th-board ${extra}">${esc((it.blocks || [[0, '']]).map(b => b[1]).join(' ').slice(0, 54))}</div>`;
    if (it.look === 'ticket') return `<div class="th th-ticket ${extra}" style="--tk:${it.tk}"><div class="tk"><b>${esc(it.tkText)}</b>${it.deadlines && it.deadlines[0] ? fmtDate(it.deadlines[0].at) : ''}</div></div>`;
    if (k === 'photo') return `<div class="th th-scene ${extra}" style="--s1:${it.s1 || '#C9A27A'};--s2:${it.s2 || '#8A5A3C'}"></div>`;
    return `<div class="th th-web ${extra}"><div class="chrome"><b></b><b></b><b></b></div><div class="c"><i class="h"></i><i></i><i></i></div></div>`;
  }
  function cardHTML(it) {
    return `<a class="card" href="#/item/${it.id}" style="--cat:${cat(it.cat).color}">
      <span class="ear" title="${esc(cat(it.cat).name)}"></span>${thumb(it)}
      <div class="body"><div class="title">${esc(it.title)}</div>
        <div class="badges">${bCourse(it.course, it.week)}${bGuard(it)}${bDeadline(it)}${it.chat ? `<span class="badge kakao">${ic('chat')}</span>` : ''}<span class="date">${ic(kindIcon(it.kind), 'sm')}${fmtDate(it.date)}</span></div>
      </div></a>`;
  }

  /* ---------- 내비게이션 (골드 표시가 미끄러지듯 이동) ---------- */
  const API_HIDE = ['docs', 'study', 'vault', 'notion'];
  const NAV = [['home', 'drop', '드롭'], ['jobs', 'pending', '처리 현황'], ['library', 'library', '라이브러리'], ['space', 'space', '내 자료 공간'], ['docs', 'mydoc', '내 문서'], ['-'], ['study', 'study', '학업'], ['tasks', 'cal', '할 일·기한'], ['vault', 'lock', '보관함'], ['-'], ['notion', 'import', '노션 가져오기'], ['settings', 'settings', '설정']];
  const pendingCount = () => state.tasks.filter(t => t.status === 'suggested').length + state.items.reduce((a, i) => a + i.deadlines.filter(d => d.status === 'suggested').length, 0);
  $('#sidebar').innerHTML = '<span class="nav-ind" id="navInd"></span><div class="nav-links" id="navLinks"></div>';
  function renderNav(route) {
    const n = pendingCount();
    $('#navLinks').innerHTML = NAV.filter(x => !API || !API_HIDE.includes(x[0])).map(x => x[0] === '-' ? '<div class="nav-sep"></div>' :
      `<a href="#/${x[0]}" class="${route === x[0] ? 'on' : ''}">${ic(x[1])}${x[2]}${x[0] === 'tasks' && n ? `<span class="count">${n}</span>` : ''}</a>`).join('') +
      `<div class="spacer"></div><div class="storage"><span>${ic('disk', 'sm')} 11.2 / 48 GB</span><div class="meter"><i style="width:23%"></i></div></div>`;
    const on = $('#navLinks a.on'), ind = $('#navInd');
    if (on) { ind.style.transform = `translateY(${on.offsetTop}px)`; ind.style.opacity = '1'; } else ind.style.opacity = '0';
    const mob = [['home', 'drop', '드롭'], ['library', 'library', '자료'], ['search', 'search', '검색'], ['tasks', 'cal', '기한'], ['more', 'more', '더보기']];
    const more = ['jobs', 'space', 'docs', 'study', 'vault', 'notion', 'settings', 'design', 'more'];
    $('#tabbar').innerHTML = mob.map(m => `<a href="#/${m[0]}" class="${route === m[0] || (m[0] === 'more' && more.includes(route)) ? 'on' : ''}">${ic(m[1])}${m[2]}</a>`).join('');
    const b = $('#aiBadge'); b.classList.toggle('wait', state.aiWait);
    b.querySelector('.txt').textContent = state.aiWait ? `AI 대기 ${Math.max(1, state.queue.filter(q => q.state === 'wait').length)}` : API && API.aiName === 'fake' ? 'AI 끔(가짜)' : 'Claude';
  }

  /* =========================================================
     기한 모음 (카톡 할 일 + 자료 속 기한)
     ========================================================= */
  function agenda() {
    const a = state.tasks.map(t => ({ id: t.id, src: 'kakao', title: t.title, at: t.due, kind: t.kind === 'event' ? 'event' : 'due', status: t.status, item: t.item, quote: t.quote, room: t.room, who: t.who }));
    state.items.forEach(it => it.deadlines.forEach((d, i) => a.push({ id: `${it.id}#${i}`, src: 'radar', title: it.title, at: d.at, kind: d.kind, status: d.status, item: it.id, loc: d.loc })));
    return a.sort((x, y) => x.at.localeCompare(y.at));
  }
  function setAgendaStatus(id, status) {
    if (id.includes('#')) { const [iid, n] = id.split('#'); item(iid).deadlines[+n].status = status; }
    else state.tasks.find(t => t.id === id).status = status;
  }
  function dlRow(e, withActions) {
    const n = dday(e.at);
    const act = withActions && e.status === 'suggested'
      ? `<span class="row"><button class="btn sm good icon" data-ok="${e.id}" aria-label="승인">${ic('check', 'sm')}</button><button class="btn sm ghost icon" data-no="${e.id}" aria-label="무시">${ic('x', 'sm')}</button></span>`
      : e.status === 'accepted' ? `<span class="badge brand">${ic('check')}</span>` : e.status === 'done' ? '<span class="badge">완료</span>' : '<span></span>';
    return `<div class="dl-row"><span class="dday ${n <= 7 && n >= 0 ? 'hot' : ''} ${n < 0 ? 'past' : ''}">${ddTxt(n)}</span>
      <a href="#/item/${e.item}${e.loc ? '?tab=body' : ''}"><div class="t">${ic(D.DL[e.kind][0], 'sm')}<span>${esc(e.src === 'radar' ? `${D.DL[e.kind][1]} · ${e.title}` : e.title)}</span></div><div class="s">${fmtDue(e.at)} · ${e.src === 'kakao' ? ic('chat', 'sm') + esc(e.room) : ic('pin', 'sm') + esc(e.loc)}</div></a>${act}</div>`;
  }
  function bindAgenda() {
    $$('[data-ok]').forEach(b => b.onclick = e => { e.preventDefault(); setAgendaStatus(b.dataset.ok, 'accepted'); toast('할 일에 넣었어요'); rerender(); });
    $$('[data-no]').forEach(b => b.onclick = e => { e.preventDefault(); setAgendaStatus(b.dataset.no, 'dismissed'); toast('무시했어요', 'x'); rerender(); });
  }

  /* =========================================================
     S01 홈 · S02 대기열
     ========================================================= */
  const FORMATS = [['photo', '사진'], ['shot', '스크린샷'], ['chat', '카톡 스샷'], ['frame', '인스타'], ['doc', 'PDF·Word'], ['sheet', 'Excel·구글 시트'], ['text', '메모·텍스트'], ['link', 'URL'], ['play', '유튜브'], ['import', '노션']];
  function pageHome() {
    const mis = course('mis');
    const recent = recentItems();
    const up = agenda().filter(e => e.status !== 'dismissed' && e.status !== 'done' && dday(e.at) >= 0).slice(0, 5);
    return `<div class="page home-c">
      ${API ? '' : `<a class="exam-banner" href="#/study/mis"><span class="d">D-${dday(mis.exam)}</span><span class="grow">${ic('study')}${mis.name} 기말 · 패키지 준비됨</span><span class="btn sm">열기</span></a>`}
      <section class="boxstage">
        <div class="dropzone flatbox" id="dropzone">
          <div class="slot" aria-hidden="true"><span class="fall"></span></div>
          <h1>여기에 던져 두세요</h1>
          <div class="composer">
            <textarea id="composeBody" placeholder="글을 쓰거나 링크를 붙여 넣으세요" aria-label="글 또는 링크"></textarea>
            <div class="composer-bar">
              <button class="plus-btn" id="plusBtn" type="button" title="파일 선택" aria-label="파일 선택">${ic('plus')}</button>
              <span class="grow"></span>
              <button class="btn primary" id="sendBtn" type="button" title="Ctrl+Enter">${ic('check', 'sm')}넣기</button>
            </div>
          </div>
          <div class="formats">${FORMATS.map(f => `<span title="${f[1]}">${ic(f[0])}</span>`).join('')}</div>
        </div>
        <button class="btn ghost sm" id="sampleBtn" ${API ? 'hidden' : ''}>${ic('play', 'sm')}예시 자료 3개 드롭</button>
      </section>
    </div>`;
  }
  const recentItems = () => state.items.filter(i => !i.inVault).slice().sort((a, b) => b.date.localeCompare(a.date)).slice(0, 6);
  // 처리 단계: 대기 → 추출 → AI 정리 → 색인 → 완료/실패  (stage = 지금 칸, done이면 4)
  const STAGES = ['대기', '추출', 'AI 정리', '색인'];
  function stateText(q) {
    const g = q.guard ? ` <span class="badge guard">${ic('shield')}${esc(q.guard)}</span>` : '';
    if (q.state === 'done') return `${ic('check', 'sm')}완료${g}`;
    if (q.state === 'fail') return `<span class="fail-txt">${ic('x', 'sm')}실패 · ${esc(STAGES[q.stage] || '')}${q.error ? ' — ' + esc(q.error) : ''}</span>`;
    if (q.state === 'wait') return `${ic('pause', 'sm')}AI 대기 · 구독 한도`;
    return `${STAGES[q.stage] || ''}…${q.stage >= 2 ? g : ''}`;
  }
  const stepCls = (q, i) => q.state === 'done' || i < q.stage ? 'done' : i === q.stage ? ({ wait: 'wait', fail: 'fail', run: 'now' }[q.state] || '') : '';
  function queueHTML(list) {
    list = list || state.queue.slice().reverse().slice(0, 6);
    if (!list.length) return `<p class="muted">${ic('inbox', 'sm')} 처리 중인 자료 없음</p>`;
    return list.map(q => {
      const it = q.itemId && item(q.itemId);
      const steps = STAGES.map((s, i) => `<i class="${stepCls(q, i)}" title="${s}"></i>`).join('');
      const tag = q.state === 'done' && it ? 'a' : 'div';
      return `<${tag} class="q-item ${q.state === 'fail' ? 'failed' : ''}" ${tag === 'a' ? `href="#/item/${it.id}"` : ''}>${thumb(it || { kind: q.kind, title: q.name, imgUrl: q.imgUrl, colors: ['#8A5A3C', '#C9A27A'], tags: [] })}
        <div style="min-width:0"><div class="q-name">${esc(q.name)}</div><div class="steps">${steps}</div><div class="q-state ${q.state === 'wait' ? 'wait' : ''}">${stateText(q)}</div>
        ${q.state === 'fail' ? `<div class="row" style="margin-top:4px"><button class="btn sm" data-retry="${q.id}">${ic('renew', 'sm')}다시 시도</button></div>` : ''}
        ${q.dupe ? `<div class="row" style="margin-top:4px"><span class="badge warn">${ic('copy')}같은 자료</span><button class="btn sm" data-merge="${q.id}">${ic('merge', 'sm')}합치기</button></div>` : ''}</div></${tag}>`;
    }).join('');
  }
  function jobRow(q) {
    const it = q.itemId && item(q.itemId);
    const labels = STAGES.concat(q.state === 'fail' ? '실패' : '완료');
    const steps = labels.map((s, i) => `<li class="${i < STAGES.length ? stepCls(q, i) : q.state === 'done' ? 'done' : q.state === 'fail' ? 'fail' : ''}">${s}</li>`).join('');
    return `<div class="job ${q.state}"><div class="job-main">${thumb(it || { kind: q.kind, title: q.name, imgUrl: q.imgUrl, colors: ['#8A5A3C', '#C9A27A'], tags: [] })}
        <div style="min-width:0"><div class="q-name">${esc(it ? it.title : q.name)}</div><div class="muted">${ic(kindIcon(q.kind), 'sm')} ${kindLabel(q.kind)}${q.at ? ' · ' + fmtDate(q.at, true) : ''}${q.tries > 1 ? ` · ${q.tries}번째 시도` : ''}</div></div></div>
      <ol class="job-steps">${steps}</ol><div class="job-state">${stateText(q)}</div>
      <div class="job-act">${q.state === 'fail' ? `<button class="btn sm primary" data-retry="${q.id}">${ic('renew', 'sm')}다시 시도</button>` : q.state === 'done' && it ? `<a class="btn sm" href="#/item/${it.id}">${ic('eye', 'sm')}열기</a>` : ''}</div></div>`;
  }
  function jobsHTML() {
    const list = state.queue.slice().reverse();
    return list.length ? list.map(jobRow).join('') : `<div class="empty">${ic('inbox', 'xl')}아직 처리한 자료가 없어요</div>`;
  }
  function jobsCount() { const c = { run: 0, wait: 0, done: 0, fail: 0 }; state.queue.forEach(q => c[q.state] = (c[q.state] || 0) + 1); return c; }
  function pageJobs() {
    const c = jobsCount();
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('pending')}처리 현황</h1><span class="muted" id="jobsSum">진행 ${c.run + c.wait} · 완료 ${c.done} · 실패 ${c.fail}</span></div>
      <div class="row"><button class="btn sm" id="retryAll" ${c.fail ? '' : 'disabled'}>${ic('renew', 'sm')}실패 모두 다시 시도</button><a class="btn sm primary" href="#/home">${ic('drop', 'sm')}자료 넣기</a></div></div>
      <p class="muted" style="margin-bottom:var(--sp-4)">${ic('shield', 'sm')} 추출이 끝나면 프라이버시 가드가 민감정보를 가린 사본만 AI로 보내요. 실패한 자료도 원본은 이미 저장돼 있어요.</p>
      <div class="jobs" id="jobsList">${jobsHTML()}</div></div>`;
  }
  function bindJobs() {
    $('#retryAll').onclick = () => state.queue.filter(q => q.state === 'fail').forEach(q => retryJob(q.id));
    if (API) API.jobs().then(js => { state.queue = js; refreshQueue(); pollJobs(); }).catch(() => {});
  }
  function refreshQueue() {
    const el = $('#queue'); if (el) el.innerHTML = queueHTML();
    const qc = $('#queueCnt'); if (qc) qc.textContent = state.queue.length;
    const j = $('#jobsList'); if (j) { j.innerHTML = jobsHTML(); const c = jobsCount(); $('#jobsSum').textContent = `진행 ${c.run + c.wait} · 완료 ${c.done} · 실패 ${c.fail}`; $('#retryAll').disabled = !c.fail; }
    const rc = $('#recentCards'); if (rc && state.items.length) rc.innerHTML = recentItems().map(cardHTML).join('');
    renderNav(navKey(parseHash().route));
  }
  function retryJob(id) {
    const q = state.queue.find(x => x.id === id); if (!q || q.state !== 'fail') return;
    if (API) { API.retry(id).then(j => { Object.assign(q, j); refreshQueue(); pollJobs(); }).catch(e => toast('다시 시도 실패: ' + e.message, 'x')); toast('다시 시도해요', 'renew'); return; }
    Object.assign(q, { state: 'run', error: '', retried: true, tries: (q.tries || 1) + 1 }); refreshQueue(); tick(q); toast('다시 시도해요', 'renew');
  }
  document.addEventListener('click', e => { const b = e.target.closest('[data-retry]'); if (!b) return; e.preventDefault(); e.stopPropagation(); retryJob(b.dataset.retry); });
  // 실제 백엔드: 진행 중인 작업이 있으면 0.9초마다 처리 현황을 다시 받아 온다
  let pollT = null;
  function upsertItem(raw) {
    const it = { ...raw, guard: raw.guard || [], deadlines: raw.deadlines || [], edited: raw.edited || [], notes: raw.notes || [] };
    const i = state.items.findIndex(x => x.id === it.id); if (i >= 0) state.items[i] = it; else state.items.push(it);
    return it;
  }
  function pollJobs() {
    if (!API || pollT) return;
    pollT = setTimeout(async () => {
      pollT = null;
      try {
        const jobs = await API.jobs();
        for (const j of jobs) {
          const old = state.queue.find(q => q.id === j.id);
          if (j.state === 'done' && j.itemId && (!old || old.state !== 'done' || !item(j.itemId))) { upsertItem(await API.item(j.itemId)); state.fts = null; }
        }
        state.queue = jobs; state.aiWait = jobs.some(j => j.state === 'wait'); refreshQueue();
        if (jobs.some(j => j.state === 'run' || j.state === 'wait')) pollJobs();
      } catch (e) { setTimeout(pollJobs, 2000); }
    }, 900);
  }
  function guessKind(name) {
    const ext = (name.split('.').pop() || '').toLowerCase();
    if (/^(png|webp|gif)$/.test(ext)) return /카톡|kakao|단톡/i.test(name) ? 'kakao' : /insta|인스타/i.test(name) ? 'insta' : 'shot';
    if (/^(jpe?g|heic)$/.test(ext)) return 'photo';
    return { pdf: 'pdf', doc: 'docx', docx: 'docx', xls: 'xlsx', xlsx: 'xlsx', csv: 'csv', txt: 'text', md: 'text', zip: 'notion' }[ext] || 'text';
  }
  const linkKind = u => /youtu\.?be/.test(u) ? 'youtube' : /instagram\.com/.test(u) ? 'insta' : /docs\.google\.com\/spreadsheets/.test(u) ? 'gsheet' : /docs\.google\.com/.test(u) ? 'gdoc' : 'url';
  function enqueue(entries) {
    const memo = ($('#memoIn') && $('#memoIn').value.trim()) || '';
    if (API) {
      entries.forEach(e => API.upload(e, memo).then(job => { state.queue = state.queue.filter(x => x.id !== job.id).concat(job); refreshQueue(); pollJobs(); })
        .catch(err => toast(`${e.name}: ${err.message}`, 'x')));
      if ($('#memoIn')) $('#memoIn').value = '';
      toast(`${entries.length}개 받음`, 'drop'); return;
    }
    entries.forEach(e => {
      const q = { id: 'q' + (++state.seq), name: e.name, kind: e.kind, stage: 0, state: 'run', guard: e.guard || '', imgUrl: e.imgUrl, preset: e.preset, memo, willWait: e.willWait, willFail: e.willFail, text: e.text, written: e.written, at: new Date().toISOString(), tries: 1 };
      if (!q.text && e.file && /\.(txt|md|markdown|csv)$/i.test(e.name)) e.file.text().then(t => { q.text = t; });
      const prev = state.queue.find(x => x.name === e.name && x.itemId && item(x.itemId));
      if (prev || state.items.some(i => i.title === e.name)) q.dupe = true;
      state.queue.push(q); tick(q);
    });
    if ($('#memoIn')) $('#memoIn').value = '';
    refreshQueue(); toast(`${entries.length}개 받음`, 'drop');
  }
  function tick(q) {
    setTimeout(() => {
      if (q.state === 'done') return;
      if (q.stage === 1 && q.willFail && !q.retried) { q.state = 'fail'; q.error = q.willFail; refreshQueue(); return; }
      if (q.stage === 2 && q.willWait && !q.resumed) {
        q.state = 'wait'; q.resumed = true; state.aiWait = true; refreshQueue();
        setTimeout(() => { q.state = 'run'; state.aiWait = state.queue.some(x => x.state === 'wait' && x !== q); refreshQueue(); tick(q); }, 5200);
        return;
      }
      q.stage++;
      if (q.stage >= STAGES.length) finish(q); else { refreshQueue(); tick(q); }
    }, 700 + Math.random() * 450);
  }
  function finish(q) {
    q.state = 'done';
    const p = q.preset || {};
    const lines = q.text ? q.text.split(/\n+/).map(x => x.trim()).filter(Boolean) : null;
    const it = Object.assign({ id: 'n' + (++state.seq), kind: q.kind, title: q.name, cat: q.kind === 'pdf' ? 'study' : 'life', date: '2026-11-23T14:05', source: q.written ? '직접 작성' : '방금 드롭', memo: q.memo, imgUrl: q.imgUrl,
      summary: lines ? lines.slice(0, 3).map(x => x.slice(0, 60)) : ['(시제품) Claude가 쓴 요약이 여기에 들어가요.', '카테고리·태그 자동.', '원본은 내 PC에 보관.'], tags: [kindLabel(q.kind)],
      blocks: lines ? lines.slice(0, 300).map((x, i) => [`${i + 1}줄`, x]) : [['p.1', q.name]], guard: [], deadlines: [], edited: [], notes: [] }, p);
    if (q.memo) it.memo = q.memo;
    state.items.push(it); q.itemId = it.id;
    if (p._task) { state.tasks.unshift(Object.assign({ item: it.id }, p._task)); toast('카톡에서 할 일 1개 찾음', 'chat'); }
    refreshQueue();
  }
  function sampleDrop() {
    enqueue([
      { name: '단톡 캡처_1123.png', kind: 'kakao', guard: '학번', preset: { title: 'DB 스터디 단톡 — 모의고사', cat: 'team', course: 'db', week: 13,
        summary: ['모의고사 11/30(일) 15시 도서관 4층.', '범위: 정규화, SQL 조인.', '기출 1개씩 가져오기.'], tags: ['스터디', '모의고사', 'SQL'], guard: [['학번', 1]],
        blocks: [['20:01', '모의고사 일요일 3시 도서관 4층 어때요?'], ['20:04', '정규화랑 조인이요. 기출 하나씩 가져와요']],
        chat: { room: 'DB 스터디 (5)', msgs: [['하은', '20:01', '모의고사 일요일 3시 도서관 4층 어때요?', 'tx'], ['나', '20:03', '좋아요! 범위는요?'], ['하은', '20:04', '정규화랑 조인이요. 기출 하나씩 가져와요'], ['도윤', '20:06', '제 학번 [학번]으로 스터디룸 예약했어요']] },
        _task: { id: 'tx', title: 'DB 스터디 모의고사', due: '2026-11-30T15:00', kind: 'event', status: 'suggested', quote: '모의고사 일요일 3시 도서관 4층 어때요?', room: 'DB 스터디 (5)', who: '하은' } } },
      { name: 'https://youtu.be/sql-join-10min', kind: 'youtube', willFail: '자막을 가져오지 못했어요(네트워크)', preset: { title: 'SQL 조인 10분 정리', cat: 'study', course: 'db', week: 13,
        summary: ['조인 4종을 표 두 개로 설명.', 'LEFT JOIN의 ON과 WHERE 차이.', '6:40 자기 조인.'], tags: ['SQL', '조인'], blocks: [['1:20', 'INNER JOIN은 양쪽에 모두 있는 행만'], ['4:05', 'LEFT JOIN에서 조건을 WHERE에 쓰면 INNER처럼 동작']] } },
      { name: 'MIS 13주차 강의자료.pdf', kind: 'pdf', willWait: true, preset: { title: 'MIS 13주차 — 클라우드와 보안.pdf', cat: 'study', course: 'mis', week: 13,
        summary: ['비용 구조가 CAPEX → OPEX.', '공유 책임 모델.', '기말 범위 포함.'], tags: ['클라우드', '보안'], blocks: [['p.2', '클라우드 도입 시 자본적 지출이 운영비로 바뀐다.'], ['p.5', '공유 책임 모델: 인프라는 업체, 데이터는 고객 책임']] } }
    ]);
  }
  function bindHome() {
    $('#plusBtn').onclick = () => $('#filePick').click();
    $('#sampleBtn').onclick = sampleDrop;
    const body = $('#composeBody');
    const submit = () => {
      const t = body.value.trim();
      if (!t) { toast('글이나 링크를 넣어 주세요', 'x'); body.focus(); return; }
      const lines = t.split(/\n+/).map(x => x.trim()).filter(Boolean);
      const urls = lines.filter(l => /^https?:\/\/\S+$/i.test(l));
      if (urls.length === lines.length) enqueue(urls.map(u => ({ name: u, kind: linkKind(u) })));
      else { const title = lines[0].slice(0, 40); enqueue([{ name: title, kind: 'text', text: t, written: true, title }]); }
      body.value = ''; body.style.height = '';
    };
    $('#sendBtn').onclick = submit;
    body.addEventListener('keydown', e => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); submit(); } });
    body.addEventListener('input', () => { body.style.height = 'auto'; body.style.height = Math.min(body.scrollHeight, 260) + 'px'; });
    const dz = $('#dropzone');
    dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('over'); });
    dz.addEventListener('dragleave', () => dz.classList.remove('over'));
    bindAgenda();
  }
  const filesToEntries = files => Array.from(files).map(f => ({ name: f.name, kind: guessKind(f.name), file: f, imgUrl: /^image\//.test(f.type) ? URL.createObjectURL(f) : undefined }));
  $('#filePick').addEventListener('change', e => { if (e.target.files.length) enqueue(filesToEntries(e.target.files)); e.target.value = ''; });
  let dragDepth = 0;
  window.addEventListener('dragenter', e => { if (e.dataTransfer && Array.from(e.dataTransfer.types).includes('Files')) { dragDepth++; $('#dropOverlay').classList.add('show'); } });
  window.addEventListener('dragleave', () => { dragDepth = Math.max(0, dragDepth - 1); if (!dragDepth) $('#dropOverlay').classList.remove('show'); });
  window.addEventListener('dragover', e => e.preventDefault());
  window.addEventListener('drop', e => { e.preventDefault(); dragDepth = 0; $('#dropOverlay').classList.remove('show'); const f = e.dataTransfer && e.dataTransfer.files; if (f && f.length) { if (parseHash().route !== 'home') location.hash = '#/home'; setTimeout(() => enqueue(filesToEntries(f)), 50); } });
  window.addEventListener('paste', e => {
    if (/INPUT|TEXTAREA/.test(document.activeElement.tagName) || document.activeElement.isContentEditable) return;
    const f = e.clipboardData && e.clipboardData.files, t = e.clipboardData && e.clipboardData.getData('text');
    if (f && f.length) enqueue(filesToEntries(f)); else if (t && /^https?:\/\//.test(t.trim())) enqueue([{ name: t.trim(), kind: linkKind(t) }]); else if (t) enqueue([{ name: t.trim().slice(0, 24) + '…', kind: 'text', text: t, written: true }]);
  });

  /* =========================================================
     S03 라이브러리
     ========================================================= */
  function pageLibrary(params) {
    if (params.get('src') === 'notion') state.lib.type = 'notion';
    const L = state.lib;
    const list = state.items.filter(it => (L.type === 'all' || kindGroup(it.kind) === L.type) && (L.cat === 'all' || it.cat === L.cat) && (L.course === 'all' || it.course === L.course))
      .sort((a, b) => L.sort === 'new' ? b.date.localeCompare(a.date) : a.date.localeCompare(b.date));
    const types = [['all', '', '전체'], ['shot', 'photo', '이미지'], ['doc', 'doc', '문서'], ['link', 'link', '링크'], ['notion', 'import', '노션'], ['mydoc', 'mydoc', '내 문서']];
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('library')}라이브러리</h1><span class="badge">${state.items.length}</span></div>
      <div class="seg"><button class="${L.view === 'grid' ? 'on' : ''}" data-view="grid" aria-label="카드">${ic('grid', 'sm')}</button><button class="${L.view === 'list' ? 'on' : ''}" data-view="list" aria-label="목록">${ic('list', 'sm')}</button></div></div>
      <div class="lib"><aside><ul class="cat-list">
        <li><button data-cat="all" class="${L.cat === 'all' ? 'on' : ''}"><span class="sw" style="background:var(--c-ink)"></span>전체<span class="n">${state.items.length}</span></button></li>
        ${D.categories.map(c => `<li><button data-cat="${c.id}" class="${L.cat === c.id ? 'on' : ''}"><span class="sw" style="background:${c.color}"></span>${c.name}<span class="n">${state.items.filter(i => i.cat === c.id).length}</span></button></li>`).join('')}
        <li style="margin-top:var(--sp-3)"><button disabled>${ic('trash', 'sm')}휴지통<span class="n">0</span></button></li></ul></aside>
      <section><div class="filters">${types.map(t => `<button class="chip ${L.type === t[0] ? 'on' : ''}" data-type="${t[0]}">${t[1] ? ic(t[1], 'sm') : ''}${t[2]}</button>`).join('')}
        <select id="courseSel" aria-label="과목"><option value="all">전체 과목</option>${D.courses.map(c => `<option value="${c.id}" ${L.course === c.id ? 'selected' : ''}>${c.name}</option>`).join('')}</select>
        <select id="sortSel" aria-label="정렬"><option value="new" ${L.sort === 'new' ? 'selected' : ''}>최신순</option><option value="old" ${L.sort === 'old' ? 'selected' : ''}>오래된순</option></select></div>
        ${list.length ? `<div class="cards ${L.view === 'list' ? 'list' : ''}">${list.map(cardHTML).join('')}</div>` : `<div class="empty">${ic('library', 'xl')}없음</div>`}
      </section></div></div>`;
  }
  function bindLibrary() {
    $$('[data-type]').forEach(b => b.onclick = () => { state.lib.type = b.dataset.type; rerender(); });
    $$('[data-cat]').forEach(b => b.onclick = () => { state.lib.cat = b.dataset.cat; rerender(); });
    $$('[data-view]').forEach(b => b.onclick = () => { state.lib.view = b.dataset.view; rerender(); });
    $('#courseSel').onchange = e => { state.lib.course = e.target.value; rerender(); };
    $('#sortSel').onchange = e => { state.lib.sort = e.target.value; rerender(); };
  }

  /* =========================================================
     S04 자료 상세 — ① 원본 ② 본문 ④ 색인 (+대화) | ③ AI 정리(편집)
     ========================================================= */
  // 실제 원본 미리보기(API 모드). AI가 본 사본 = 가드가 가린 글
  const maskClient = t => t.replace(/(?<!\d)\d{6}\s?-\s?[1-4]\d{6}(?!\d)/g, '[주민등록번호]').replace(/(?<!\d)01[016789][-\s.]?\d{3,4}[-\s.]?\d{4}(?!\d)/g, '[전화번호]')
    .replace(/[\w.+-]+@[\w-]+(?:\.[\w-]+)+/g, '[이메일]').replace(/(?<!\d)\d{2,6}-\d{2,6}-\d{2,8}(?:-\d{1,4})?(?!\d)/g, m => m.replace(/\D/g, '').length >= 10 ? '[계좌번호]' : m).replace(/(?<!\d)20\d{8}(?!\d)/g, '[학번]');
  const fmtSize = n => n > 1048576 ? (n / 1048576).toFixed(1) + ' MB' : Math.max(1, Math.round(n / 1024)) + ' KB';
  function realPreview(it, masked) {
    const head = `<div class="muted" style="margin-bottom:var(--sp-2)">${ic(kindIcon(it.kind), 'sm')} ${esc(it.originalName || '')} · ${fmtSize(it.size || 0)}</div>`;
    if (it.imgUrl) return head + `<img src="${it.originalUrl}" alt="${esc(it.title)}" class="real-img">${masked ? `<p class="muted">${ic('shield', 'sm')} MVP: 이미지는 원본을 Claude가 직접 읽어요. 로컬 OCR·블러는 다음 단계.</p>` : ''}`;
    if (it.kind === 'pdf' && !masked) return head + `<iframe class="real-pdf" src="${it.originalUrl}" title="원본 PDF"></iframe>`;
    const text = (it.blocks || []).map(b => b[1]).join('\n');
    return head + `<pre class="real-text">${esc(masked ? maskClient(text) : text) || '(글자 없음)'}</pre>`;
  }
  function previewHTML(it, masked) {
    if (API && it.originalUrl) return realPreview(it, masked);
    if (it.chat) {
      const msgs = it.chat.msgs.map(m => {
        const me = m[0] === '나'; let t = esc(m[2]);
        t = masked ? t.replace(/\[(.+?)\]/g, '<span class="masked">$1$1</span>') : t.replace(/\[전화번호\]/g, '010-4821-7730').replace(/\[계좌번호\]/g, '3333-21-884920').replace(/\[학번\]/g, '20231187');
        return `${me ? '' : `<span class="who">${esc(m[0])}</span>`}<span class="b ${me ? 'me' : ''}">${t}</span>`;
      }).join('');
      return `<div class="th th-kakao"><span class="room">${esc(it.chat.room)}</span>${msgs}</div>`;
    }
    const h = thumb(it);
    return masked && guardCount(it) ? h.replace('class="th ', 'class="th th-blur ') : h;
  }
  function pageItem(id, params) {
    const it = item(id);
    if (!it) return `<div class="page empty">${ic('library', 'xl')}없는 자료 <a class="btn" href="#/library">라이브러리</a></div>`;
    const tab = params.get('tab') || 'orig', hl = (params.get('hl') || '').split('|').filter(Boolean), view = params.get('view') || 'orig';
    const rel = D.links.filter(l => l[0] === id || l[1] === id).map(l => ({ it: item(l[0] === id ? l[1] : l[0]), why: l[2] })).filter(r => r.it);
    state.items.filter(x => x.id !== id && x.cat === it.cat && !rel.some(r => r.it.id === x.id)).slice(0, Math.max(0, 3 - rel.length)).forEach(x => rel.push({ it: x, why: '같은 주제' }));
    const g = guardCount(it), blocks = it.blocks || [];
    const hitIdx = blocks.map((b, i) => hl.some(k => b[1].toLowerCase().includes(k.toLowerCase())) ? i : -1).filter(i => i >= 0);
    const markup = t => { let s = esc(t); hl.forEach(k => { s = s.replace(new RegExp(reEsc(esc(k)), 'gi'), x => `<mark>${x}</mark>`); }); return s; };
    const words = [...new Set(blocks.flatMap(b => b[1].split(/[\s,.:·()\/]+/)).filter(w => w.length >= 2))].slice(0, 14);
    const ed = f => it.edited.includes(f) ? `<span class="badge edited" title="직접 수정함, AI가 덮어쓰지 않음">${ic('edit')}</span>` : '';
    const T = (k, label) => `<button class="${tab === k ? 'on' : ''}" data-tab="${k}">${label}</button>`;
    const myTasks = state.tasks.filter(t => t.item === id);
    const ENT = { 사람: 'user', 기관: 'building', 날짜: 'calendar' };
    return `<div class="page">
      <div class="row" style="justify-content:space-between;align-items:flex-start">
        <div style="flex:1;min-width:260px"><input class="title-edit" id="titleEdit" value="${esc(it.title)}" aria-label="제목">
          <div class="meta-line"><span class="badge course" style="background:${cat(it.cat).color}">${esc(cat(it.cat).name)}</span><span class="badge">${ic(kindIcon(it.kind))}${kindLabel(it.kind)}</span>${bCourse(it.course, it.week)}<span class="muted">${esc(it.source)} · ${fmtDate(it.date, true)}</span>${ed('title')}</div></div>
        <div class="row"><a class="btn" href="#/docs/new?src=${id}">${ic('mydoc', 'sm')}새 문서</a><button class="icon-btn" id="delBtn" aria-label="휴지통으로">${ic('trash')}</button></div>
      </div>
      <div class="detail">
        <section>
          <div class="tabs" role="tablist">${T('orig', '<span class="num">1</span>원본')}${T('body', '<span class="num">2</span>본문')}${T('index', '<span class="num">4</span>색인')}${it.chat ? T('chat', ic('chat', 'sm') + '대화') : ''}</div>
          <div data-pane="orig" ${tab === 'orig' ? '' : 'hidden'}>
            <div class="row" style="margin-bottom:var(--sp-3);justify-content:space-between"><div class="seg"><button class="${view === 'orig' ? 'on' : ''}" data-view="orig">${ic('eye', 'sm')}원본</button><button class="${view === 'ai' ? 'on' : ''}" data-view="ai">${ic('shield', 'sm')}AI가 본 사본</button></div>
              <div class="row">${API ? `<a class="btn sm" href="${it.originalUrl}" target="_blank" rel="noopener">${ic('external', 'sm')}열기</a><a class="btn sm" href="${it.originalUrl}" download="${esc(it.originalName || it.title)}">${ic('download', 'sm')}원본</a>` : `<button class="btn sm" data-toast="원본 열기 (시제품)">${ic('external', 'sm')}열기</button><button class="btn sm" data-toast="원본 내려받기 (시제품)">${ic('download', 'sm')}원본</button>`}</div></div>
            <div class="preview">${previewHTML(it, view === 'ai')}</div>
            ${it.studyHint ? `<p class="muted" style="margin-top:var(--sp-2)">${ic('study', 'sm')} ${esc(it.studyHint)}</p>` : ''}
          </div>
          <div data-pane="body" ${tab === 'body' ? '' : 'hidden'}>
            <div class="row" style="justify-content:space-between;margin-bottom:var(--sp-3)"><span class="muted">${blocks.length}블록${hitIdx.length ? ` · <mark>${hitIdx.length}곳 일치</mark>` : ''}</span><button class="btn sm" id="blkEdit">${ic('edit', 'sm')}오탈자 고치기</button></div>
            <div class="blocks stagger" id="blocks">${blocks.map((b, i) => `<div class="block ${hitIdx.includes(i) ? 'hit' : ''}" id="blk${i}"><span class="loc">${ic('pin', 'sm')}${esc(b[0])}</span><span class="txt">${markup(b[1])}</span></div>`).join('')}</div>
          </div>
          <div data-pane="index" ${tab === 'index' ? '' : 'hidden'}>
            <div class="index-grid"><div class="stat"><b>${words.length + it.tags.length}</b><span>${ic('hash', 'sm')}키워드</span></div><div class="stat"><b>${Math.max(3, blocks.length * 2)}</b><span>${ic('compass', 'sm')}의미 조각</span></div><div class="stat"><b>${rel.length}</b><span>${ic('link', 'sm')}연결</span></div></div>
            <div class="row">${it.tags.concat(words).slice(0, 18).map(w => `<span class="chip">${esc(w)}</span>`).join('')}</div>
            <p class="muted" style="margin-top:var(--sp-3)">${ic('renew', 'sm')} ②·③이 바뀌면 자동 재색인</p>
          </div>
          ${it.chat ? `<div data-pane="chat" ${tab === 'chat' ? '' : 'hidden'}><div class="chat">${it.chat.msgs.map(m => `<div class="m ${m[0] === '나' ? 'me' : ''} ${m[3] ? 'hit' : ''}">${m[0] === '나' ? '' : `<div class="w">${esc(m[0])}</div>`}${m[0] === '나' ? `<span class="tm">${m[1]}</span>` : ''}<span class="t">${esc(m[2])}</span>${m[0] !== '나' ? `<span class="tm">${m[1]}</span>` : ''}${m[3] ? `<div><a class="flag" href="#/tasks">${ic('clock', 'sm')}할 일</a></div>` : ''}</div>`).join('')}</div></div>` : ''}
        </section>
        <aside class="stack">
          <div class="panel accent">
            <div class="panel-title"><h2 class="row"><span class="num on">3</span>AI 정리</h2><button class="btn sm primary" id="saveBtn">저장</button></div>
            <div class="field"><label>요약 ${ed('summary')}</label><textarea class="sum-edit" id="sumEdit">${esc(it.summary.join('\n'))}</textarea></div>
            <dl class="kv" style="margin-top:var(--sp-3)">
              <dt>${ic('layers', 'sm')}주제 ${ed('cat')}</dt><dd><select class="input" id="catSel" style="min-height:30px;padding:2px 8px">${D.categories.map(x => `<option value="${x.id}" ${x.id === it.cat ? 'selected' : ''}>${x.name}</option>`).join('')}</select></dd>
              <dt>${ic('study', 'sm')}과목 ${ed('course')}</dt><dd><select class="input" id="courseEdit" style="min-height:30px;padding:2px 8px"><option value="">—</option>${D.courses.map(x => `<option value="${x.id}" ${x.id === it.course ? 'selected' : ''}>${x.name}</option>`).join('')}</select></dd>
              <dt>${ic('tag', 'sm')}태그 ${ed('tags')}</dt><dd>${it.tags.map(t => `<span class="tag-edit">${esc(t)}<button data-untag="${esc(t)}" aria-label="${esc(t)} 빼기">${ic('x', 'sm')}</button></span>`).join('')}<input class="add-tag" id="addTag" placeholder="+ 태그"></dd>
              <dt>${ic('edit', 'sm')}메모 ${ed('memo')}</dt><dd style="display:block"><input class="input" id="memoEdit" value="${esc(it.memo || '')}" placeholder="저장 이유"></dd>
              ${it.ent ? Object.entries(it.ent).map(([k, v]) => `<dt>${ic(ENT[k] || 'tag', 'sm')}${k}</dt><dd>${v.map(x => `<span class="chip">${esc(x)}</span>`).join('')}</dd>`).join('') : ''}
            </dl>
            ${it.deadlines.length ? `<div style="margin-top:var(--sp-3)">${it.deadlines.map((d, i) => dlRow({ id: `${it.id}#${i}`, src: 'radar', title: it.title, at: d.at, kind: d.kind, status: d.status, item: it.id, loc: d.loc }, true)).join('')}</div>` : ''}
            ${myTasks.length ? `<div style="margin-top:var(--sp-2)">${myTasks.map(t => dlRow({ id: t.id, src: 'kakao', title: t.title, at: t.due, kind: t.kind === 'event' ? 'event' : 'due', status: t.status, item: id, room: t.room }, true)).join('')}</div>` : ''}
            <div class="guard-strip ${g ? '' : 'none'}">${ic('shield', 'sm')}${g ? `${it.guard.map(f => `${f[0]} ${f[1]}`).join(' · ')} 가리고 전송` : '가릴 내용 없음'}</div>
          </div>
          <div class="panel notes-panel"><div class="panel-title"><h2 class="row">${ic('edit')}메모</h2><span class="muted">${(it.notes || []).length}개 · 검색됨</span></div>
            <div class="notes" id="notes">${(it.notes || []).map(n => `<div class="note" data-note="${n.id}"><div class="note-txt" tabindex="0" title="눌러서 고치기">${esc(n.text)}</div>
              <div class="note-meta"><span>${fmtDate(n.at, true)}${n.updated ? ' · 고침' : ''}</span><button class="icon-btn" data-note-del="${n.id}" aria-label="메모 삭제">${ic('trash', 'sm')}</button></div></div>`).join('')}</div>
            <textarea class="input note-new" id="noteNew" rows="2" placeholder="메모 추가 · Enter 저장, Shift+Enter 줄바꿈" aria-label="새 메모"></textarea></div>
          <div><div class="section-title" style="margin-top:0">${ic('link')}<h3>이어지는 자료</h3></div>
            <div class="related stagger">${rel.slice(0, 5).map(r => `<a class="rel" href="#/item/${r.it.id}">${thumb(r.it)}<div><b>${esc(r.it.title)}</b><span>${esc(r.why)}</span></div></a>`).join('')}</div></div>
        </aside>
      </div></div>`;
  }
  const mark = (it, f) => { if (!it.edited.includes(f)) it.edited.push(f); };
  const persist = it => { state.fts = null; if (API) API.saveItem(it).then(r => r && r.edited && (it.edited = r.edited)).catch(e => toast('저장 실패: ' + e.message, 'x')); };
  // 메모: 그 자리에서 추가 · 고치기(눌러서 편집, Enter/바깥 클릭 저장, Esc 취소) · 삭제
  function bindNotes(it) {
    const box = $('#noteNew'); if (!box) return;
    const after = () => { state.fts = null; rerender(); };
    box.addEventListener('keydown', async e => {
      if (e.key !== 'Enter' || e.shiftKey || e.isComposing) return;
      e.preventDefault(); const text = box.value.trim(); if (!text) return;
      try {
        const n = API ? await API.addNote(it.id, text) : { id: 'm' + (++state.seq), text, at: new Date().toISOString() };
        it.notes = (it.notes || []).concat(n); after(); setTimeout(() => $('#noteNew') && $('#noteNew').focus(), 0);
      } catch (err) { toast('메모 저장 실패: ' + err.message, 'x'); }
    });
    $$('#notes .note').forEach(el => {
      const n = it.notes.find(x => x.id === el.dataset.note), t = $('.note-txt', el);
      const start = () => { if (t.isContentEditable) return; t.contentEditable = 'true'; t.focus(); };
      t.addEventListener('click', start);
      t.addEventListener('keydown', e => {
        if (!t.isContentEditable) { if (e.key === 'Enter') { e.preventDefault(); start(); } return; }
        if (e.key === 'Escape') { t.textContent = n.text; t.contentEditable = 'false'; }
        if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); t.blur(); }
      });
      t.addEventListener('blur', async () => {
        if (!t.isContentEditable) return; t.contentEditable = 'false';
        const text = t.innerText.trim();
        if (!text) { t.textContent = n.text; toast('빈 메모는 삭제 버튼으로 지워요', 'x'); return; }
        if (text === n.text) return;
        try { const r = API ? await API.updateNote(n.id, text) : { ...n, text, updated: new Date().toISOString() }; Object.assign(n, r); toast('메모 고쳤어요'); after(); }
        catch (err) { t.textContent = n.text; toast('메모 저장 실패: ' + err.message, 'x'); }
      });
    });
    $$('[data-note-del]').forEach(b => b.onclick = async () => {
      try { if (API) await API.deleteNote(b.dataset.noteDel); it.notes = it.notes.filter(x => x.id !== b.dataset.noteDel); toast('메모 지웠어요', 'trash'); after(); }
      catch (err) { toast('삭제 실패: ' + err.message, 'x'); }
    });
  }
  function bindItem(id, params) {
    const it = item(id); if (!it) return;
    const setParam = (k, v) => { params.set(k, v); history.replaceState(null, '', `#/item/${id}?${params}`); rerender(); };
    $$('[data-tab]').forEach(b => b.onclick = () => setParam('tab', b.dataset.tab));
    $$('[data-view]').forEach(b => b.onclick = () => setParam('view', b.dataset.view));
    $$('[data-untag]').forEach(b => b.onclick = () => { it.tags = it.tags.filter(t => t !== b.dataset.untag); mark(it, 'tags'); persist(it); rerender(); });
    $('#addTag').addEventListener('keydown', e => { if (e.key === 'Enter' && e.target.value.trim()) { it.tags.push(e.target.value.trim()); mark(it, 'tags'); persist(it); rerender(); setTimeout(() => $('#addTag') && $('#addTag').focus(), 0); } });
    $('#saveBtn').onclick = () => {
      const chk = (f, a, b) => { if (String(a) !== String(b)) mark(it, f); };
      const title = $('#titleEdit').value.trim() || it.title, sum = $('#sumEdit').value.split('\n').map(s => s.trim()).filter(Boolean);
      chk('title', title, it.title); chk('summary', sum.join('|'), it.summary.join('|')); chk('cat', $('#catSel').value, it.cat); chk('course', $('#courseEdit').value, it.course || ''); chk('memo', $('#memoEdit').value.trim(), it.memo || '');
      Object.assign(it, { title, summary: sum, cat: $('#catSel').value, course: $('#courseEdit').value || undefined, memo: $('#memoEdit').value.trim() });
      persist(it); toast('저장했어요 · 원본은 그대로'); rerender();
    };
    const be = $('#blkEdit');
    if (be) be.onclick = () => {
      const on = $('#blocks').dataset.edit === '1';
      $$('#blocks .txt').forEach((t, i) => { t.contentEditable = on ? 'false' : 'true'; if (on) it.blocks[i][1] = t.textContent; });
      $('#blocks').dataset.edit = on ? '0' : '1'; be.innerHTML = on ? `${ic('edit', 'sm')}오탈자 고치기` : `${ic('check', 'sm')}완료`;
      if (on) { if (API) API.saveBlocks(it).catch(e => toast('저장 실패: ' + e.message, 'x')); state.fts = null; toast('다시 색인했어요', 'renew'); }
    };
    bindNotes(it);
    $('#delBtn').onclick = () => { if (API) API.deleteItem(id).catch(e => toast('삭제 실패: ' + e.message, 'x')); state.items = state.items.filter(x => x.id !== id); state.fts = null; toast('휴지통 · 30일 보관', 'trash'); location.hash = '#/library'; };
    bindAgenda();
    if (params.get('tab') === 'body') { const h = $('.block.hit'); if (h) setTimeout(() => h.scrollIntoView({ block: 'center', behavior: reduceMotion ? 'auto' : 'smooth' }), 380); }
  }

  /* =========================================================
     S05 검색
     ========================================================= */
  const STOP = ['내가', '메모에', '메모', '이라고', '라고', '쓴', '자료', '저장한', '저장했던', '캡처한', '찾아줘', '찾아', '거', '것', '그', '했던', '본', '봤던', '에서', '있던', '파일', '저장', '받은', '찍은', '올린', '관련', '좀'];
  function parseQuery(q) {
    const conds = []; let rest = ' ' + q + ' ';
    const take = re => { const m = rest.match(re); if (m) rest = rest.replace(m[0], ' '); return m; };
    const m = take(/['‘’"“”]([^'‘’"“”]+)['‘’"“”]/); if (m) conds.push({ k: 'memo', v: m[1], icon: 'edit', label: `메모 “${m[1]}”` });
    if (take(/지난\s?달/)) conds.push({ k: 'month', v: '2026-10', icon: 'calendar', label: '10월' });
    else if (take(/이번\s?달/)) conds.push({ k: 'month', v: '2026-11', icon: 'calendar', label: '11월' });
    else if (take(/이번\s?주/)) conds.push({ k: 'after', v: '2026-11-23', icon: 'calendar', label: '이번 주' });
    else if (take(/지난\s?번|예전에|전에/)) conds.push({ k: 'past', icon: 'history', label: '예전에 저장' });
    if (take(/pdf/i)) conds.push({ k: 'kind', v: ['pdf'], icon: 'doc', label: 'PDF' });
    if (take(/유튜브|영상/)) conds.push({ k: 'kind', v: ['youtube'], icon: 'play', label: '유튜브' });
    if (take(/엑셀|xlsx|csv|시트/i)) conds.push({ k: 'kind', v: ['xlsx', 'csv', 'gsheet'], icon: 'sheet', label: '표' });
    if (take(/인스타(그램)?/)) conds.push({ k: 'kind', v: ['insta'], icon: 'frame', label: '인스타' });
    else if (take(/카톡|카카오톡?|단톡/)) conds.push({ k: 'kind', v: ['kakao'], icon: 'chat', label: '카톡' });
    else if (take(/노션/)) conds.push({ k: 'kind', v: ['notion'], icon: 'import', label: '노션' });
    else if (take(/스샷|스크린샷|캡처/)) conds.push({ k: 'kind', v: ['kakao', 'insta', 'shot'], icon: 'shot', label: '스샷' });
    else if (take(/사진/)) conds.push({ k: 'kind', v: ['photo'], icon: 'photo', label: '사진' });
    take(/캡처한|캡처/);
    if (take(/파란\s?색|파랑|파란|남색|블루/)) conds.push({ k: 'color', icon: 'palette', label: '파란 계열' });
    D.courses.forEach(c => { if (rest.includes(c.name)) { rest = rest.replace(c.name, ' '); conds.push({ k: 'course', v: c.id, icon: 'study', label: c.name }); } });
    rest.split(/\s+/).filter(w => !STOP.includes(w)).map(w => w.length > 2 ? w.replace(/(에서|으로|에게|이라고|라고|을|를|은|는|의|에|로)$/, '') : w)
      .filter(w => w.length >= 2 && !STOP.includes(w)).forEach(w => conds.push({ k: 'kw', v: w, icon: 'search', label: w }));
    return conds;
  }
  const hay = it => [it.title, it.summary.join(' '), it.tags.join(' '), (it.blocks || []).map(b => b[1]).join(' '), it.memo, (it.notes || []).map(n => n.text).join(' '), cat(it.cat).name, course(it.course) ? course(it.course).name : ''].join(' ').toLowerCase();
  function runSearch(conds) {
    const kws = conds.filter(c => c.k === 'kw'), col = conds.find(c => c.k === 'color');
    const out = [];
    state.items.forEach(it => {
      const ok = []; let s = 0, fail = false;
      conds.forEach(c => {
        if (c.k === 'memo') (it.memo || '').includes(c.v) ? (ok.push(c), s += 40) : fail = true;
        if (c.k === 'month') it.date.startsWith(c.v) ? (ok.push(c), s += 15) : fail = true;
        if (c.k === 'after') it.date >= c.v ? (ok.push(c), s += 15) : fail = true;
        if (c.k === 'past' && dday(it.date) < -7) { ok.push(c); s += 5; }
        if (c.k === 'kind') c.v.includes(it.kind) ? (ok.push(c), s += 15) : fail = true;
        if (c.k === 'course') it.course === c.v ? (ok.push(c), s += 20) : fail = true;
        if (c.k === 'color' && isBlue(it)) { ok.push(c); s += 25; }
        if (c.k === 'kw' && (state.fts ? state.fts.hit(it.id, c.v) : hay(it).includes(c.v.toLowerCase()))) { ok.push(c); s += 22 + (it.title.toLowerCase().includes(c.v.toLowerCase()) ? 10 : 0); }
      });
      if (fail || !conds.length) return;
      if ((kws.length || col) && !(kws.some(c => ok.includes(c)) || (col && ok.includes(col)))) return;
      out.push({ it, s, ok });
    });
    out.sort((a, b) => b.s - a.s);
    const max = out.length ? out[0].s : 1; out.forEach(r => r.pct = Math.round(45 + 55 * r.s / max));
    return out;
  }
  function evidence(it, conds) {
    const kws = conds.filter(c => c.k === 'kw').map(c => c.v);
    if (conds.some(c => c.k === 'memo')) return { loc: `${ic('edit', 'sm')}메모`, html: `<mark>${esc(it.memo)}</mark>` };
    const sv = state.fts && state.fts.best(it.id);   // 서버가 찾은 원문 일치 위치(블록)
    const b = sv ? [sv.loc, sv.text] : (it.blocks || []).find(x => kws.some(k => x[1].toLowerCase().includes(k.toLowerCase())));
    let s = esc(b ? b[1] : it.summary[0]);
    kws.forEach(k => { s = s.replace(new RegExp(reEsc(esc(k)), 'gi'), x => `<mark>${x}</mark>`); });
    if (conds.some(c => c.k === 'color') && isBlue(it)) s += ' ' + (it.colors || []).map(c => `<span style="display:inline-block;width:10px;height:10px;border-radius:2px;background:${c};vertical-align:-1px"></span>`).join(' ');
    return { loc: b ? `${ic('pin', 'sm')}${esc(b[0])}` : '요약', html: s };
  }
  const EXAMPLES = ['지난번 저장한 브랜드 사례', '지난달 저장한 일본 여행 PDF', '인스타에서 캡처한 파란색 패키지', "내가 메모에 '수업 활용'이라고 쓴 자료", '카톡에서 받은 발표 마감'];
  function pageSearch(params) {
    const q = (params.get('q') || '').trim(), mode = params.get('mode') || 'find';
    $('#searchInput').value = q;
    if (!q) return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('search')}검색</h1></div></div><div class="examples stagger">${EXAMPLES.map(e => `<button data-q="${esc(e)}">${ic('search', 'sm')}${esc(e)}</button>`).join('')}</div></div>`;
    const removed = (params.get('drop') || '').split('|').filter(Boolean);
    const conds = parseQuery(q).filter(c => !removed.includes(c.label));
    const kws0 = conds.filter(c => c.k === 'kw').map(c => c.v), ftsKey = kws0.join(' ');
    if (API && kws0.length && (!state.fts || state.fts.key !== ftsKey)) {
      API.search(ftsKey).then(f => { f.key = ftsKey; state.fts = f; if (parseHash().route === 'search') rerender(); }).catch(e => toast('검색 실패: ' + e.message, 'x'));
      return `<div class="page"><p class="query-line">“${esc(q)}”</p><div class="empty">${ic('search', 'xl')}전문 검색 중…</div></div>`;
    }
    const res = runSearch(conds), kws = kws0;
    const link = it => `#/item/${it.id}?tab=body${kws.length ? '&hl=' + encodeURIComponent(kws.join('|')) : ''}`;
    const answer = mode === 'answer' && res.length ? `<div class="panel accent answer">
      <p>가장 가까운 자료는 <b>${esc(res[0].it.title)}</b><a class="cite" href="${link(res[0].it)}">1</a>이에요. ${esc(res[0].it.summary[0])} ${esc(res[0].it.summary[1] || '')}</p>
      ${res[1] ? `<p>함께 볼 자료: ${esc(res[1].it.title)}<a class="cite" href="${link(res[1].it)}">2</a>${res[2] ? `, ${esc(res[2].it.title)}<a class="cite" href="${link(res[2].it)}">3</a>` : ''}</p>` : ''}
      <span class="muted">${ic('shield', 'sm')} 가린 사본만 근거로 사용</span></div>` : '';
    // 기본은 종류별 묶음 보기. 예전 목록은 주소에 &view=list
    if (params.get('view') !== 'list') return groupedSearch(q, conds, res, link, mode, answer);
    return `<div class="page"><p class="query-line">“${esc(q)}”</p>
      <div class="row" style="margin-bottom:var(--sp-4)">${conds.map(c => `<span class="chip q">${ic(c.icon, 'sm')}${esc(c.label)}<button data-drop="${esc(c.label)}" aria-label="${esc(c.label)} 빼기">${ic('x', 'sm')}</button></span>`).join('')}</div>
      <div class="row" style="margin-bottom:var(--sp-4);justify-content:space-between">
        <div class="seg"><button class="${mode === 'find' ? 'on' : ''}" data-mode="find">${ic('library', 'sm')}자료 ${res.length}</button><button class="${mode === 'answer' ? 'on' : ''}" data-mode="answer">${ic('bulb', 'sm')}답변</button></div>
        ${res.length ? `<a class="btn" href="#/space?ids=${res.map(r => r.it.id).join(',')}&q=${encodeURIComponent(kws.join(' '))}">${ic('space', 'sm')}공간에서 보기</a>` : ''}</div>
      ${answer}
      ${res.length ? `<div class="results">${res.map(r => { const ev = evidence(r.it, conds); return `<div class="res" style="--cat:${cat(r.it.cat).color}">
          <input type="checkbox" data-sel="${r.it.id}" ${state.sel.has(r.it.id) ? 'checked' : ''} aria-label="새 문서에 쓸 자료로 선택">
          <a href="${link(r.it)}">${thumb(r.it)}</a>
          <div style="min-width:0"><a class="t" href="${link(r.it)}">${esc(r.it.title)}</a><div class="why"><span class="loc">${ev.loc}</span>${ev.html}</div>
            <div class="row">${r.ok.map(c => `<span class="badge brand">${ic(c.icon)}${esc(c.label)}</span>`).join('')}${bGuard(r.it)}<span class="badge">${fmtDate(r.it.date)}</span></div></div>
          <div class="score">관련도<div class="meter" style="margin-top:4px"><i style="width:${r.pct}%"></i></div></div></div>`; }).join('')}</div>`
        : `<div class="empty">${ic('search', 'xl')}<div class="row">${conds.map(c => `<button class="btn sm" data-drop="${esc(c.label)}">${ic('x', 'sm')}${esc(c.label)}</button>`).join('')}</div></div>`}
      <div class="select-bar" id="selBar" ${state.sel.size ? '' : 'hidden'}><span><b id="selN">${state.sel.size}</b>개 선택</span><a class="btn primary" id="selDoc" href="#/docs/new?src=${[...state.sel].join(',')}">${ic('mydoc', 'sm')}새 문서</a></div></div>`;
  }
  /* 검색 결과: 종류별 묶음 + 미리보기 창 */
  const GROUPS = [['shot', 'photo', '스샷·사진', ['kakao', 'shot', 'photo', 'insta']], ['doc', 'doc', '문서', ['pdf', 'docx', 'xlsx', 'csv', 'gsheet', 'gdoc']], ['link', 'link', '링크', ['url', 'youtube']], ['memo', 'text', '메모', []]];
  const groupOf = k => (GROUPS.find(g => g[3].includes(k)) || GROUPS[3])[0];
  let peekData = {};
  function groupedSearch(q, conds, res, link, mode, answer) {
    const kws = conds.filter(c => c.k === 'kw').map(c => c.v);
    const guardMark = it => bGuard(it) ? `<span class="g-guard" title="AI로 보내기 전에 가림" aria-label="가린 정보 있음">${ic('shield', 'sm')}</span>` : '';
    peekData = {};
    const row = r => {
      const ev = evidence(r.it, conds); peekData[r.it.id] = { r, ev, href: link(r.it) };
      return `<button type="button" class="g-row" data-peek="${r.it.id}">${thumb(r.it)}<span class="g-text"><b>${esc(r.it.title)}</b><span class="why">${ev.html}</span></span>${guardMark(r.it)}</button>`;
    };
    const secs = GROUPS.map(g => {
      const list = res.filter(r => groupOf(r.it.kind) === g[0]); if (!list.length) return '';
      return `<section class="g-sec"><h2>${ic(g[1])}${g[2]}<b>${list.length}</b></h2>${list.slice(0, 2).map(row).join('')}${list.length > 2 ? `<div class="g-rest" hidden>${list.slice(2).map(row).join('')}</div><button type="button" class="btn ghost sm g-more">더보기 ${list.length - 2}</button>` : ''}</section>`;
    }).join('');
    return `<div class="page"><p class="query-line">“${esc(q)}”</p>
      <div class="g-top"><div class="row">${conds.map(c => `<span class="chip q">${ic(c.icon, 'sm')}${esc(c.label)}<button data-drop="${esc(c.label)}" aria-label="${esc(c.label)} 빼기">${ic('x', 'sm')}</button></span>`).join('')}</div>
        <div class="g-tools"><button type="button" class="icon-btn${mode === 'answer' ? ' on' : ''}" data-mode="${mode === 'answer' ? 'find' : 'answer'}" title="답변 보기" aria-label="답변 보기" aria-pressed="${mode === 'answer'}">${ic('bulb')}</button>${res.length ? `<a class="icon-btn" href="#/space?ids=${res.map(r => r.it.id).join(',')}&q=${encodeURIComponent(kws.join(' '))}" title="공간에서 보기" aria-label="공간에서 보기">${ic('space')}</a>` : ''}</div></div>
      <div class="g-wrap">${answer}${secs || `<div class="empty">${ic('search', 'xl')}</div>`}</div>
      <div class="g-modal" id="peek" hidden></div></div>`;
  }
  function bindPeek() {
    const m = $('#peek'); if (!m) return;
    const close = () => { m.hidden = true; };
    $$('.g-more').forEach(b => b.onclick = () => { b.previousElementSibling.hidden = false; b.hidden = true; });
    $$('[data-peek]').forEach(b => b.onclick = () => {
      const p = peekData[b.dataset.peek], it = p.r.it;
      m.innerHTML = `<div class="g-card" role="dialog" aria-modal="true"><button type="button" class="g-close" aria-label="닫기">${ic('x')}</button><div class="g-big">${thumb(it)}</div><h3>${esc(it.title)}</h3><p class="why">${p.ev.html}</p><div class="row">${(it.tags || []).slice(0, 3).map(t => `<span class="badge">${esc(t)}</span>`).join('')}${bGuard(it)}<span class="badge">${fmtDate(it.date)}</span></div><a class="btn primary g-open" href="${p.href}">${ic('external', 'sm')}열기</a></div>`;
      m.hidden = false; m.querySelector('.g-close').onclick = close; m.querySelector('.g-close').focus();
    });
    m.onclick = e => { if (e.target === m) close(); };
    m.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
  }
  function bindSearch(params) {
    bindPeek();
    $$('[data-q]').forEach(b => b.onclick = () => go('search', { q: b.dataset.q }));
    $$('[data-mode]').forEach(b => b.onclick = () => { params.set('mode', b.dataset.mode); history.replaceState(null, '', `#/search?${params}`); rerender(); });
    $$('[data-drop]').forEach(b => b.onclick = () => { const d = (params.get('drop') || '').split('|').filter(Boolean); d.push(b.dataset.drop); params.set('drop', d.join('|')); history.replaceState(null, '', `#/search?${params}`); rerender(); });
    $$('[data-sel]').forEach(c => c.onchange = () => {
      c.checked ? state.sel.add(c.dataset.sel) : state.sel.delete(c.dataset.sel);
      $('#selBar').hidden = !state.sel.size; $('#selN').textContent = state.sel.size; $('#selDoc').href = `#/docs/new?src=${[...state.sel].join(',')}`;
    });
  }

  /* =========================================================
     S06 내 자료 공간 (Three.js) v2
     - 빛나는 노드 + 곡선 연결 + 연결선을 따라 흐르는 빛 입자
     - 들어올 때 자료가 주제(허브)에서 피어나는 연출
     - 초점 모드: 자료를 누르면 이웃만 남고 연결 이유가 떠오름
     - 주제 안으로 들어가기: 카드가 고리 모양으로 정렬
     - 레이어(주제·과목·민감도·기한)는 색·밝기가 부드럽게 바뀜
     ========================================================= */
  let G = null;
  const LAYERS = [['topic', 'layers', '주제'], ['course', 'study', '과목'], ['guard', 'shield', '민감도'], ['due', 'clock', '기한']];
  const SPACE_C = { guard: '#86CFA6', due: '#F0B060', vault: '#F08A96', dim: '#5A4A3E', pending: 0x8C7B6D, star: 0xE8D3B0, gold: 0xD9B77E, flow: 0xF3D9A4 };
  function pageSpace(params) {
    return `<div class="page wide">
      <div class="page-head"><div class="left"><h1>${ic('space')}내 자료 공간</h1></div>
        <div class="input-icon" style="width:260px">${ic('search')}<input class="input" id="spaceQ" placeholder="공간에서 찾기" value="${esc(params.get('q') || '')}" aria-label="공간에서 찾기"></div></div>
      <div class="space-tools">
        <div class="seg"><button class="on" data-dim="3">3D 공간</button><button data-dim="2">2D 지도</button></div>
        <button class="btn" id="sAll">${ic('fit', 'sm')}전체 보기</button><button class="icon-btn" id="sIn" aria-label="확대">${ic('plus', 'sm')}</button><button class="icon-btn" id="sOut" aria-label="축소">${ic('minus', 'sm')}</button><button class="icon-btn" id="sRot" aria-label="자동 회전" aria-pressed="true">${ic('rotate', 'sm')}</button><button class="icon-btn" id="sFlow" aria-label="연결 흐름" aria-pressed="true">${ic('sparkle', 'sm')}</button>
        <span class="grow"></span>
        <div class="seg" role="group" aria-label="레이어">${LAYERS.map((l, i) => `<button class="${i ? '' : 'on'}" data-layer="${l[0]}">${ic(l[1], 'sm')}${l[2]}</button>`).join('')}</div>
      </div>
      <div class="space" id="spaceWrap">
        <canvas id="space" aria-label="내 자료 공간 3D 지도"></canvas>
        <div class="s-crumb" id="sCrumb" hidden><button class="btn sm" id="sBack">${ic('back', 'sm')}<span>전체</span></button></div>
        <div class="s-info" id="sInfo"></div><div class="s-tip" id="sTip"></div>
        <div class="s-hint"><span>${ic('rotate', 'sm')}드래그</span><span>${ic('eye', 'sm')}클릭 초점</span><span>${ic('enter', 'sm')}더블클릭 열기</span><span>Esc 해제</span></div>
      </div>
      <div class="space-foot"><div class="legend" id="sLegend"></div><span><b>${D.categories.length}</b>개 주제 · <b>${state.items.length}</b>개 자료 · <b>${D.links.length}</b>개 연결 · 대기 ${D.pending.length}</span></div></div>`;
  }
  function roundRect(ctx, x, y, w, h, r) { ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r); ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath(); }
  function drawIcon(ctx, name, x, y, size, color, lw = 1.6) { ctx.save(); ctx.translate(x, y); ctx.scale(size / 24, size / 24); ctx.strokeStyle = color; ctx.lineWidth = lw; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.stroke(new Path2D(ICONS[name] || ICONS.doc)); ctx.restore(); }
  function spriteFrom(cv, div) {
    const tex = new THREE.CanvasTexture(cv); tex.minFilter = THREE.LinearFilter;
    const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: tex, depthTest: false, depthWrite: false, transparent: true }));
    sp.scale.set(cv.width / div, cv.height / div, 1); sp.renderOrder = 10; return sp;
  }
  function pillSprite(text, opt = {}) {
    const fs = opt.fs || 40, cv = document.createElement('canvas'), ctx = cv.getContext('2d');
    ctx.font = `600 ${fs}px "IBM Plex Sans KR", sans-serif`;
    const dot = opt.dot ? 30 : 0, w = Math.ceil(ctx.measureText(text).width) + 40 + dot; cv.width = w; cv.height = fs + 28;
    ctx.font = `600 ${fs}px "IBM Plex Sans KR", sans-serif`;
    ctx.fillStyle = opt.bg || 'rgba(18,12,9,.85)'; roundRect(ctx, 1, 1, w - 2, cv.height - 2, cv.height / 2 - 1); ctx.fill();
    ctx.strokeStyle = opt.line || 'rgba(217,183,126,.4)'; ctx.lineWidth = 2; roundRect(ctx, 1, 1, w - 2, cv.height - 2, cv.height / 2 - 1); ctx.stroke();
    if (opt.dot) { ctx.fillStyle = opt.dot; ctx.beginPath(); ctx.arc(26, cv.height / 2, 7, 0, Math.PI * 2); ctx.fill(); }
    ctx.fillStyle = opt.color || '#FFFFFF'; ctx.textBaseline = 'middle'; ctx.fillText(text, 20 + dot, cv.height / 2 + 2);
    return spriteFrom(cv, opt.div || 6.5);
  }
  function cardSprite(it, color) {
    const cv = document.createElement('canvas'), ctx = cv.getContext('2d'); cv.width = 380; cv.height = 124;
    ctx.fillStyle = '#261C16'; roundRect(ctx, 1, 1, 378, 122, 14); ctx.fill();
    ctx.strokeStyle = '#4A392C'; ctx.lineWidth = 2; roundRect(ctx, 1, 1, 378, 122, 14); ctx.stroke();
    ctx.fillStyle = color; roundRect(ctx, 1, 1, 10, 122, 5); ctx.fill();
    ctx.fillStyle = '#31251D'; roundRect(ctx, 24, 18, 88, 88, 12); ctx.fill();
    drawIcon(ctx, kindIcon(it.kind), 44, 38, 48, '#D9B77E', 1.5);
    ctx.fillStyle = '#FFFFFF'; ctx.font = '600 24px "IBM Plex Sans KR", sans-serif'; ctx.textBaseline = 'alphabetic';
    let line = '', y = 46, lines = 0;
    for (const ch of it.title) { if (ctx.measureText(line + ch).width > 236) { ctx.fillText(line, 128, y); line = ch; y += 32; if (++lines === 2) { line = ''; break; } } else line += ch; }
    if (line && lines < 2) ctx.fillText(line, 128, y);
    ctx.font = '20px "IBM Plex Sans KR", sans-serif'; ctx.fillStyle = '#A8968A'; ctx.fillText(`${kindLabel(it.kind)} · ${fmtDate(it.date || '2026-11-23')}`, 128, 104);
    return spriteFrom(cv, 13);
  }
  function glowTexture() {
    const cv = document.createElement('canvas'); cv.width = cv.height = 128; const ctx = cv.getContext('2d');
    const gr = ctx.createRadialGradient(64, 64, 0, 64, 64, 64);
    gr.addColorStop(0, 'rgba(255,255,255,1)'); gr.addColorStop(.18, 'rgba(255,255,255,.55)'); gr.addColorStop(.45, 'rgba(255,255,255,.12)'); gr.addColorStop(1, 'rgba(255,255,255,0)');
    ctx.fillStyle = gr; ctx.fillRect(0, 0, 128, 128);
    const t = new THREE.CanvasTexture(cv); return t;
  }
  const clamp01 = x => Math.max(0, Math.min(1, x));
  const easeOut = t => 1 - Math.pow(1 - t, 4);
  const easeBack = t => { const c1 = 1.4, c3 = c1 + 1; return 1 + c3 * Math.pow(t - 1, 3) + c1 * Math.pow(t - 1, 2); };

  function initSpace(params) {
    const wrap = $('#spaceWrap'), canvas = $('#space');
    if (!window.THREE || !THREE.OrbitControls) { wrap.innerHTML = `<div class="empty">${ic('space', 'xl')}Three.js 연결 필요 (인터넷 확인 후 새로고침)</div>`; return; }
    const V = (x, y, z) => new THREE.Vector3(x, y, z);
    const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true }); renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    const scene = new THREE.Scene(); scene.fog = new THREE.FogExp2(0x120C09, 0.0016);
    const camera = new THREE.PerspectiveCamera(55, 1, 1, 4000);
    const controls = new THREE.OrbitControls(camera, canvas);
    Object.assign(controls, { enableDamping: true, dampingFactor: .08, autoRotate: !reduceMotion, autoRotateSpeed: .4, minDistance: 22, maxDistance: 700 });
    scene.add(new THREE.AmbientLight(0xfff3e6, .55)); const dl = new THREE.DirectionalLight(0xffe8cc, .85); dl.position.set(80, 120, 100); scene.add(dl);
    const glowTex = glowTexture();
    // 별과 금빛 먼지
    const rs = seeded('stars'), sp = []; for (let i = 0; i < 700; i++) { const r = 600 + rs() * 600, t = rs() * 6.283, p = Math.acos(2 * rs() - 1); sp.push(r * Math.sin(p) * Math.cos(t), r * Math.sin(p) * Math.sin(t), r * Math.cos(p)); }
    const sg = new THREE.BufferGeometry(); sg.setAttribute('position', new THREE.Float32BufferAttribute(sp, 3));
    scene.add(new THREE.Points(sg, new THREE.PointsMaterial({ color: SPACE_C.star, size: 1.4, transparent: true, opacity: .45, fog: false })));
    const ds = seeded('dust'), dp = []; for (let i = 0; i < 260; i++) dp.push((ds() - .5) * 420, (ds() - .5) * 260, (ds() - .5) * 420);
    const dg = new THREE.BufferGeometry(); dg.setAttribute('position', new THREE.Float32BufferAttribute(dp, 3));
    const dust = new THREE.Points(dg, new THREE.PointsMaterial({ color: SPACE_C.gold, size: 2.2, map: glowTex, transparent: true, opacity: .35, depthWrite: false, blending: THREE.AdditiveBlending })); scene.add(dust);
    const world = new THREE.Group(); scene.add(world);
    const g = G = { renderer, scene, camera, controls, world, flat: false, layer: 'topic', hl: null, nodes: [], pick: [], links: [], spokes: [], hubs: {}, edgeLabels: [], parts: [], fly: null, raf: 0, sel: null, hover: null, focusHub: null, flow: !reduceMotion, introAt: performance.now() };
    window.DMI_SPACE = g; // 시제품 점검용
    const HOME = { pos: V(0, 80, 270), tgt: V(0, -4, 0) };
    const hubY = [34, -22, 40, -36, 14, -44];
    const hubPos = i => { const a = i / D.categories.length * Math.PI * 2 - Math.PI / 2; return g.flat ? V(Math.cos(a) * 130, Math.sin(a) * 95, 0) : V(Math.cos(a) * 125, hubY[i], Math.sin(a) * 125); };
    const itemPos = (id, hp) => { const r = seeded(id); return hp.clone().add(V(r() - .5, r() - .5, g.flat ? 0 : r() - .5).normalize().multiplyScalar(24 + r() * 20)); };
    const within = (it, n) => (it.deadlines || []).some(d => d.status !== 'dismissed' && dday(d.at) >= 0 && dday(d.at) <= n);
    const nearestDue = it => { const d = (it.deadlines || []).filter(x => x.status !== 'dismissed' && dday(x.at) >= 0).sort((a, b) => a.at.localeCompare(b.at))[0]; return d ? dday(d.at) : null; };
    const curveLine = (color, op) => { const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(25 * 3), 3)); const mat = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0, depthWrite: false }); const l = new THREE.Line(geo, mat); l.userData.base = op; world.add(l); return l; };

    function build() {
      while (world.children.length) { const o = world.children.pop(); o.traverse && o.traverse(x => { x.geometry && x.geometry.dispose(); if (x.material) { x.material.map && x.material.map !== glowTex && x.material.map.dispose(); x.material.dispose(); } }); }
      Object.assign(g, { nodes: [], pick: [], links: [], spokes: [], hubs: {}, edgeLabels: [], parts: [] });
      // 허브
      D.categories.forEach((c, i) => {
        const p = hubPos(i);
        const m = new THREE.Mesh(new THREE.SphereGeometry(6.5, 40, 40), new THREE.MeshStandardMaterial({ color: c.color, emissive: c.color, emissiveIntensity: .5, roughness: .3, metalness: .2 }));
        m.position.copy(p); m.userData = { hub: c }; world.add(m); g.pick.push(m);
        const glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: c.color, transparent: true, opacity: .55, depthWrite: false, blending: THREE.AdditiveBlending })); glow.scale.set(40, 40, 1); glow.position.copy(p); world.add(glow);
        const halo = new THREE.Mesh(new THREE.RingGeometry(9.6, 10.1, 64), new THREE.MeshBasicMaterial({ color: SPACE_C.gold, transparent: true, opacity: .35, side: THREE.DoubleSide, depthWrite: false })); halo.position.copy(p); world.add(halo);
        const label = pillSprite(c.name, { dot: c.color }); label.position.copy(p).add(V(0, 14, 0)); world.add(label);
        g.hubs[c.id] = { c, mesh: m, glow, halo, label, pos: p, cur: p };
      });
      // 주제끼리 관계 (금빛 곡선)
      D.hubLinks.forEach(([a, b]) => g.links.push({ A: g.hubs[a], B: g.hubs[b], kind: 'hub', line: curveLine(SPACE_C.gold, .4), op: 0, tOp: .4 }));
      // 자료 노드
      const deg = {}; D.links.forEach(l => { deg[l[0]] = (deg[l[0]] || 0) + 1; deg[l[1]] = (deg[l[1]] || 0) + 1; });
      const byId = {};
      const addNode = (it, kind, idx) => {
        const hub = g.hubs[it.cat], home = itemPos(it.id, hub.pos);
        const size = kind === 'vault' ? 2.4 : 1.9 + (deg[it.id] || 0) * .42;
        const node = { it, kind, hub, home, cur: hub.pos.clone(), ringPos: null, size, delay: .15 + idx * .028, color: new THREE.Color(cat(it.cat).color), tColor: new THREE.Color(cat(it.cat).color), op: 1, tOp: 1, sc: 1, tSc: 1, cardOp: 0 };
        const geo = kind === 'vault' ? new THREE.BoxGeometry(size * 1.5, size * 1.5, size * 1.5) : new THREE.SphereGeometry(size, 24, 24);
        node.mesh = new THREE.Mesh(geo, kind === 'pending' ? new THREE.MeshBasicMaterial({ color: SPACE_C.pending, wireframe: true, transparent: true, opacity: .7 }) : new THREE.MeshStandardMaterial({ color: node.color, emissive: node.color, emissiveIntensity: .35, roughness: .35, metalness: .1, transparent: true }));
        world.add(node.mesh);
        node.glow = new THREE.Sprite(new THREE.SpriteMaterial({ map: glowTex, color: node.color, transparent: true, opacity: 0, depthWrite: false, blending: THREE.AdditiveBlending })); node.glow.scale.setScalar(size * 7); world.add(node.glow);
        const hit = new THREE.Mesh(new THREE.SphereGeometry(size + 2.6, 8, 8), new THREE.MeshBasicMaterial({ visible: false })); hit.userData = { node }; world.add(hit); node.hit = hit; g.pick.push(hit);
        if (kind === 'item') {
          node.card = cardSprite(it, cat(it.cat).color); node.card.material.opacity = 0; node.card.visible = false; node.card.userData = { node }; world.add(node.card); g.pick.push(node.card);
          if (guardCount(it)) { node.ring = new THREE.Mesh(new THREE.TorusGeometry(size + 1.8, .35, 8, 48), new THREE.MeshBasicMaterial({ color: SPACE_C.guard, transparent: true, opacity: 0, depthWrite: false })); world.add(node.ring); }
          const dd = nearestDue(it);
          if (dd !== null && dd <= 40) { node.due = dd; node.ddLabel = pillSprite(ddTxt(dd), { fs: 30, div: 7.5, color: '#1C1410', bg: dd <= 7 ? '#F0B060' : '#D9B77E', line: 'rgba(0,0,0,0)' }); node.ddLabel.material.opacity = 0; world.add(node.ddLabel); }
          if (it.source === '방금 드롭') node.isNew = true;
        }
        if (kind !== 'vault') g.spokes.push({ node, line: (() => { const geo = new THREE.BufferGeometry(); geo.setAttribute('position', new THREE.BufferAttribute(new Float32Array(6), 3)); const l = new THREE.Line(geo, new THREE.LineBasicMaterial({ color: cat(it.cat).color, transparent: true, opacity: 0, depthWrite: false })); world.add(l); return l; })(), op: 0, tOp: .22 });
        g.nodes.push(node); byId[it.id] = node;
      };
      state.items.forEach((it, i) => addNode(it, 'item', i));
      D.pending.forEach((it, i) => addNode({ ...it, tags: [], summary: [] }, 'pending', state.items.length + i));
      D.vaultItems.forEach((it, i) => addNode({ ...it, tags: [], summary: [] }, 'vault', state.items.length + 5 + i));
      // 보관함 돔 (민감도 레이어)
      const vaults = g.nodes.filter(n => n.kind === 'vault');
      if (vaults.length) {
        const c = vaults.reduce((a, n) => a.add(n.home), V(0, 0, 0)).multiplyScalar(1 / vaults.length);
        vaults.forEach((n, i) => { const a = i / vaults.length * Math.PI * 2; n.home = c.clone().add(V(Math.cos(a) * 4, Math.sin(a) * 2, g.flat ? 0 : Math.sin(a) * 4)); });
        g.dome = new THREE.Mesh(new THREE.IcosahedronGeometry(11, 1), new THREE.MeshBasicMaterial({ color: SPACE_C.vault, wireframe: true, transparent: true, opacity: 0, depthWrite: false })); g.dome.position.copy(c); world.add(g.dome);
        g.domeLabel = pillSprite('보관함', { fs: 30, div: 7.5, color: '#F08A96', line: 'rgba(240,138,150,.5)' }); g.domeLabel.position.copy(c).add(V(0, 16, 0)); g.domeLabel.material.opacity = 0; world.add(g.domeLabel);
      }
      // 자료끼리 관계
      D.links.forEach(l => { const A = byId[l[0]], B = byId[l[1]]; if (A && B) g.links.push({ A, B, reason: l[2], kind: 'item', line: curveLine(0xF6EBDD, .32), op: 0, tOp: .32 }); });
      // 흐르는 빛 입자
      g.links.forEach((lk, i) => { const n = lk.kind === 'hub' ? 3 : 2; for (let k = 0; k < n; k++) g.parts.push({ lk, t: (k / n + seeded('p' + i)() * .3) % 1, sp: (lk.kind === 'hub' ? .05 : .09) * (.8 + seeded('s' + i + k)() * .4) }); });
      const pg = new THREE.BufferGeometry();
      pg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(g.parts.length * 3), 3));
      pg.setAttribute('color', new THREE.BufferAttribute(new Float32Array(g.parts.length * 3), 3));
      g.partPts = new THREE.Points(pg, new THREE.PointsMaterial({ size: 3.4, map: glowTex, vertexColors: true, transparent: true, depthWrite: false, blending: THREE.AdditiveBlending }));
      world.add(g.partPts);
      computeTargets();
    }
    // 곡선 계산: 두 점 사이를 바깥쪽·위로 살짝 부풀린 2차 베지어
    function ctrlOf(a, b) {
      const mid = a.clone().add(b).multiplyScalar(.5), d = a.distanceTo(b);
      if (g.flat) { const n = V(-(b.y - a.y), b.x - a.x, 0).normalize(); return mid.add(n.multiplyScalar(d * .18)); }
      const out = mid.clone(); out.y = 0; if (out.lengthSq() < 1) out.set(1, 0, 0);
      return mid.add(out.normalize().multiplyScalar(d * .16)).add(V(0, d * .14, 0));
    }
    const bez = (a, c, b, t, o) => { const u = 1 - t; return o.set(u * u * a.x + 2 * u * t * c.x + t * t * b.x, u * u * a.y + 2 * u * t * c.y + t * t * b.y, u * u * a.z + 2 * u * t * c.z + t * t * b.z); };
    const neighborsOf = node => { const s = new Set([node]); g.links.forEach(l => { if (l.kind !== 'item') return; if (l.A === node) s.add(l.B); if (l.B === node) s.add(l.A); }); return s; };

    function computeTargets() {
      const L = g.layer, hl = g.hl, focus = g.sel || g.hover, nb = focus ? neighborsOf(focus) : null;
      g.nodes.forEach(n => {
        const it = n.it; let col = cat(it.cat).color, op = 1;
        if (n.kind === 'item') {
          if (L === 'course') { const c = course(it.course); col = c ? c.color : SPACE_C.dim; op = c ? 1 : .22; }
          if (L === 'guard') { op = guardCount(it) ? 1 : .16; col = guardCount(it) ? SPACE_C.guard : SPACE_C.dim; }
          if (L === 'due') { const hot = n.due !== undefined; op = hot ? 1 : .14; col = hot ? (n.due <= 7 ? '#F0B060' : '#D9B77E') : SPACE_C.dim; }
          if (hl) { const on = hl.has(it.id); op = on ? 1 : .07; if (on) col = '#FFF4DE'; }
        }
        if (n.kind === 'vault') { col = SPACE_C.vault; op = L === 'guard' ? 1 : 0; }
        if (n.kind === 'pending') op = .75;
        if (nb && n.kind !== 'vault') op *= nb.has(n) ? 1 : .1;
        if (g.focusHub && n.hub.c.id !== g.focusHub) op *= .15;
        n.tColor.set(col); n.tOp = op;
        n.tSc = n === focus ? 1.55 : (hl && hl.has(it.id)) ? 1.45 : 1;
      });
      g.links.forEach(l => {
        let op = l.kind === 'hub' ? .4 : (L === 'topic' ? .32 : .08);
        if (l.kind === 'item') {
          if (hl) op = hl.has(l.A.it.id) && hl.has(l.B.it.id) ? .75 : .03;
          if (nb) op = (l.A === focus || l.B === focus) ? .9 : .03;
          if (g.focusHub) op = (l.A.hub.c.id === g.focusHub || l.B.hub.c.id === g.focusHub) ? Math.max(op, .45) : .03;
        } else if (nb || hl || g.focusHub) op = .12;
        l.tOp = op;
      });
      g.spokes.forEach(s => { s.tOp = .24 * Math.min(1, s.node.tOp * 1.2); });
      // 초점 자료의 연결 이유 표시
      g.edgeLabels.forEach(e => { world.remove(e.sp); e.sp.material.map.dispose(); e.sp.material.dispose(); });
      g.edgeLabels = [];
      if (g.sel && g.sel.kind === 'item') g.links.filter(l => l.kind === 'item' && (l.A === g.sel || l.B === g.sel)).forEach(l => { const sp = pillSprite(l.reason, { fs: 26, div: 9, color: '#F3D9A4' }); sp.material.opacity = 0; world.add(sp); g.edgeLabels.push({ l, sp }); });
      const legend = L === 'course' ? D.courses.map(c => `<span><i style="background:${c.color}"></i>${c.short}</span>`).join('')
        : L === 'guard' ? `<span><i style="background:${SPACE_C.guard}"></i>가린 자료 ${state.items.filter(i => guardCount(i)).length}</span><span><i style="background:${SPACE_C.vault};border-radius:2px"></i>보관함 ${D.vaultItems.length}</span>`
        : L === 'due' ? `<span><i style="background:#F0B060"></i>7일 안</span><span><i style="background:#D9B77E"></i>40일 안</span>`
        : D.categories.map(c => `<span><i style="background:${c.color}"></i>${c.name} ${state.items.filter(i => i.cat === c.id).length}</span>`).join('') + '<span><i style="background:transparent;border:1px dashed var(--c-ink-3)"></i>분석 대기</span>';
      $('#sLegend').innerHTML = legend;
    }

    function flyTo(pos, tgt, dur = 1100) { g.fly = { p0: camera.position.clone(), t0: controls.target.clone(), p1: pos, t1: tgt, s: performance.now(), dur: reduceMotion ? 1 : dur }; }
    function stopRotate() { controls.autoRotate = false; $('#sRot').setAttribute('aria-pressed', 'false'); }
    function enterHub(c) {
      const h = g.hubs[c.id], dir = camera.position.clone().sub(h.pos).normalize();
      if (g.flat) dir.set(0, 0, 1);
      const dest = h.pos.clone().add(dir.clone().multiplyScalar(88));
      // 카드가 카메라를 바라보는 고리 모양으로 정렬
      const up0 = V(0, 1, 0), right = g.flat ? V(1, 0, 0) : up0.clone().cross(dir).normalize(), up = g.flat ? V(0, 1, 0) : dir.clone().cross(right).normalize();
      const mine = g.nodes.filter(n => n.kind === 'item' && n.hub === h), R = 26 + mine.length * 1.6;
      g.nodes.forEach(n => { n.ringPos = null; });
      mine.forEach((n, i) => { const a = i / mine.length * Math.PI * 2 + Math.PI / 2; n.ringPos = h.pos.clone().add(right.clone().multiplyScalar(Math.cos(a) * R)).add(up.clone().multiplyScalar(Math.sin(a) * R * .72)); });
      g.focusHub = c.id; g.sel = null; flyTo(dest, h.pos.clone(), 1300); stopRotate();
      $('#sCrumb').hidden = false; $('#sBack span').textContent = `전체 · ${c.name}`; showInfo(null); computeTargets();
    }
    g.enterHub = enterHub;
    const flatPos = () => V(0, 0, Math.max(300, 175 / (Math.tan(27.5 * Math.PI / 180) * camera.aspect)));
    function goHome() {
      g.nodes.forEach(n => { n.ringPos = null; }); g.focusHub = null; g.sel = null; showInfo(null);
      flyTo(g.flat ? flatPos() : HOME.pos.clone(), g.flat ? V(0, 0, 0) : HOME.tgt.clone(), 1300); $('#sCrumb').hidden = true; computeTargets();
    }
    function focusNode(n) {
      g.sel = n; stopRotate();
      // 초점 자료와 이웃이 한 화면에 들어오도록 거리 계산
      const target = (n.ringPos || n.home).clone(), dir = g.flat ? V(0, 0, 1) : camera.position.clone().sub(target).normalize();
      const nb = [...neighborsOf(n)].map(x => (x.ringPos || x.home));
      const r = Math.min(52, Math.max(22, ...nb.map(p => p.distanceTo(target))));
      flyTo(target.clone().add(dir.multiplyScalar(r * 2.1 + 34)), target, 1100);
      computeTargets(); showInfo(n);
    }
    g.focusNode = focusNode;
    function clearFocus() { if (g.sel) { g.sel = null; computeTargets(); showInfo(null); } else if (g.focusHub) goHome(); }
    function dolly(f) { const off = camera.position.clone().sub(controls.target).multiplyScalar(f); flyTo(controls.target.clone().add(off), controls.target.clone(), 450); }
    function frameSet(ids) {
      const pts = g.nodes.filter(n => ids.has(n.it.id)).map(n => n.home); if (!pts.length) return;
      const c = pts.reduce((a, p) => a.add(p), V(0, 0, 0)).multiplyScalar(1 / pts.length), r = Math.max(30, ...pts.map(p => p.distanceTo(c)));
      const dir = g.flat ? V(0, 0, 1) : camera.position.clone().sub(controls.target).normalize();
      flyTo(c.clone().add(dir.multiplyScalar(r * 2.6 + 50)), c, 1200); stopRotate();
    }
    function size() { const w = wrap.clientWidth, h = wrap.clientHeight; renderer.setSize(w, h, false); camera.aspect = w / h; camera.updateProjectionMatrix(); }
    g.ro = new ResizeObserver(size); g.ro.observe(wrap);

    // 정보 패널
    function showInfo(n) {
      const info = $('#sInfo');
      if (!n) { info.classList.remove('show'); return; }
      const close = `<button class="x" aria-label="닫기">${ic('x', 'sm')}</button>`;
      if (n.hubInfo) {
        const c = n.hubInfo, its = state.items.filter(i => i.cat === c.id);
        info.innerHTML = `${close}<h3 class="row"><span style="width:9px;height:9px;border-radius:50%;background:${c.color}"></span>${esc(c.name)}</h3><p class="muted">${its.length}개 자료 · 최근 ${fmtDate(its.map(i => i.date).sort().pop())}</p><button class="btn sm primary" id="sEnter">${ic('enter', 'sm')}들어가기</button>`;
        $('#sEnter').onclick = () => enterHub(c);
      } else {
        const it = n.it, k = n.kind;
        const rel = g.links.filter(l => l.kind === 'item' && (l.A === n || l.B === n)).map(l => ({ o: l.A === n ? l.B : l.A, why: l.reason }));
        info.innerHTML = `${close}${thumb(it, k === 'vault' ? 'th-blur' : '')}<h3>${esc(it.title)}</h3>
          <div class="row" style="margin:var(--sp-2) 0">${k === 'pending' ? `<span class="badge warn">${ic(it.status === 'ai_wait' ? 'pause' : 'pending')}${it.status === 'ai_wait' ? 'AI 대기' : '대기'}</span>` : k === 'vault' ? `<span class="badge danger">${ic('lock')}보관함 · AI 전송 0회</span>` : `${bGuard(it)}${bDeadline(it)}${bCourse(it.course, it.week)}`}</div>
          ${k === 'item' ? `<p class="muted" style="margin:0 0 var(--sp-3)">${esc(it.summary[0])}</p>
            ${rel.length ? `<div class="stack" style="gap:6px;margin-bottom:var(--sp-3)">${rel.map(r => `<button class="btn sm ghost" style="justify-content:flex-start" data-jump="${r.o.it.id}">${ic('link', 'sm')}<span style="overflow:hidden;text-overflow:ellipsis">${esc(r.o.it.title)}</span><span class="muted" style="margin-left:auto">${esc(r.why)}</span></button>`).join('')}</div>` : ''}
            <a class="btn sm primary" href="#/item/${it.id}">${ic('external', 'sm')}열기</a>` : k === 'vault' ? `<a class="btn sm" href="#/vault">${ic('lock', 'sm')}PIN</a>` : ''}`;
        $$('[data-jump]', info).forEach(b => b.onclick = () => { const t = g.nodes.find(x => x.it.id === b.dataset.jump); if (t) focusNode(t); });
      }
      info.classList.add('show'); info.querySelector('.x').onclick = clearFocus;
    }

    // 입력
    const ray = new THREE.Raycaster(), mouse = new THREE.Vector2();
    function pick(e) {
      const r = canvas.getBoundingClientRect(); mouse.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1); ray.setFromCamera(mouse, camera);
      const hits = ray.intersectObjects(g.pick.filter(o => o.visible !== false && !(o.userData.node && o.userData.node.tOp < .3) && !(o.isSprite && !o.visible)));
      const o = hits[0] && hits[0].object; if (!o) return null;
      return o.userData.hub ? { hub: o.userData.hub } : { node: o.userData.node };
    }
    let down = null, lastClick = { t: 0, key: '' };
    canvas.addEventListener('pointerdown', e => { down = [e.clientX, e.clientY]; g.fly = null; });
    canvas.addEventListener('pointerup', e => {
      if (!down || Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5) { down = null; return; } down = null;
      const p = pick(e), now = performance.now(), key = p ? (p.hub ? 'h' + p.hub.id : 'n' + p.node.it.id) : '';
      const dbl = key && key === lastClick.key && now - lastClick.t < 340; lastClick = { t: now, key };
      if (!p) { clearFocus(); return; }
      if (p.hub) { if (dbl) enterHub(p.hub); else showInfo({ hubInfo: p.hub }); return; }
      if (dbl && p.node.kind === 'item') { location.hash = `#/item/${p.node.it.id}`; return; }
      focusNode(p.node);
    });
    const tip = $('#sTip');
    canvas.addEventListener('pointermove', e => {
      if (down) return;
      const p = pick(e), r = wrap.getBoundingClientRect();
      const hov = p && p.node && p.node.kind !== 'vault' ? p.node : null;
      if (hov !== g.hover) { g.hover = hov; if (!g.sel) computeTargets(); }
      if (p) { Object.assign(tip.style, { display: 'block', left: e.clientX - r.left + 14 + 'px', top: e.clientY - r.top + 14 + 'px' }); tip.textContent = p.hub ? p.hub.name : p.node.it.title; canvas.style.cursor = 'pointer'; }
      else { tip.style.display = 'none'; canvas.style.cursor = ''; }
    });
    canvas.addEventListener('pointerleave', () => { tip.style.display = 'none'; if (g.hover) { g.hover = null; if (!g.sel) computeTargets(); } });
    const onKey = e => { if (e.key === 'Escape' && G === g) clearFocus(); };
    window.addEventListener('keydown', onKey); g.offKey = () => window.removeEventListener('keydown', onKey);
    $$('[data-dim]').forEach(b => b.onclick = () => { $$('[data-dim]').forEach(x => x.classList.toggle('on', x === b)); g.flat = b.dataset.dim === '2'; controls.enableRotate = !g.flat; if (g.flat) stopRotate(); g.focusHub = null; g.sel = null; build(); g.nodes.forEach(n => n.cur.copy(n.home)); g.introAt = performance.now() - 5000; goHome(); });
    $$('[data-layer]').forEach(b => b.onclick = () => { $$('[data-layer]').forEach(x => x.classList.toggle('on', x === b)); g.layer = b.dataset.layer; computeTargets(); });
    $('#sAll').onclick = goHome; $('#sBack').onclick = goHome;
    $('#sIn').onclick = () => dolly(.7); $('#sOut').onclick = () => dolly(1.4);
    $('#sRot').onclick = e => { controls.autoRotate = !controls.autoRotate; e.currentTarget.setAttribute('aria-pressed', String(controls.autoRotate)); };
    $('#sFlow').onclick = e => { g.flow = !g.flow; e.currentTarget.setAttribute('aria-pressed', String(g.flow)); };
    const runQ = (v, frame) => { v = v.trim().toLowerCase(); g.hl = v ? new Set(state.items.filter(it => v.split(/\s+/).some(w => hay(it).includes(w))).map(i => i.id)) : null; g.sel = null; showInfo(null); computeTargets(); if (frame && g.hl && g.hl.size) frameSet(g.hl); };
    let qT; $('#spaceQ').addEventListener('input', e => { clearTimeout(qT); qT = setTimeout(() => runQ(e.target.value, true), 280); });
    if (matchMedia('(max-width: 767px)').matches) { g.flat = true; controls.enableRotate = false; controls.autoRotate = false; $('#sRot').setAttribute('aria-pressed', 'false'); $$('[data-dim]').forEach(x => x.classList.toggle('on', x.dataset.dim === '2')); }
    $('#sFlow').setAttribute('aria-pressed', String(g.flow));
    build(); size();
    // 입장: 멀리서 다가오며 자료가 주제에서 피어난다
    const startPos = g.flat ? flatPos() : HOME.pos.clone(), startTgt = g.flat ? V(0, 0, 0) : HOME.tgt.clone();
    camera.position.copy(startPos.clone().multiplyScalar(reduceMotion ? 1 : 1.9)); controls.target.copy(startTgt); controls.update(); flyTo(startPos, startTgt, 1800);
    if (reduceMotion) g.introAt = performance.now() - 5000;
    if (params.get('ids')) { g.hl = new Set(params.get('ids').split(',')); computeTargets(); setTimeout(() => G === g && frameSet(g.hl), 1900); } else if (params.get('q')) setTimeout(() => G === g && runQ(params.get('q'), true), 1900);

    // 매 프레임
    const tmp = V(0, 0, 0), tmp2 = V(0, 0, 0);
    let last = performance.now();
    (function loop() {
      g.raf = requestAnimationFrame(loop);
      const now = performance.now(), dt = Math.min(.05, (now - last) / 1000), t = now / 1000, intro = (now - g.introAt) / 1000; last = now;
      const k = 1 - Math.pow(.001, dt);           // 프레임 속도와 무관한 부드러운 보간 계수
      if (g.fly) { const f = Math.min(1, (now - g.fly.s) / g.fly.dur), e = easeOut(f); camera.position.lerpVectors(g.fly.p0, g.fly.p1, e); controls.target.lerpVectors(g.fly.t0, g.fly.t1, e); if (f >= 1) g.fly = null; }
      const lineIn = clamp01((intro - 1.1) / .9);
      g.nodes.forEach(n => {
        const target = n.ringPos || n.home, p = clamp01((intro - n.delay) / .9);
        if (p < 1) n.cur.copy(n.hub.pos).lerp(target, easeBack(p)); else n.cur.lerp(target, k * .9);
        n.color.lerp(n.tColor, k); n.op += (n.tOp - n.op) * k; n.sc += (n.tSc - n.sc) * k;
        const appear = clamp01(p * 1.6);
        let pulse = 1;
        if (g.layer === 'due' && n.due !== undefined && n.due <= 7) pulse = 1 + .22 * Math.sin(t * 5);
        if (n.isNew) pulse *= 1 + .18 * Math.sin(t * 3);
        const m = n.mesh; m.position.copy(n.cur); m.scale.setScalar(Math.max(.001, appear * n.sc * pulse)); m.visible = n.op > .01;
        if (n.kind === 'pending') { m.material.opacity = (.35 + .3 * Math.sin(t * 3)) * appear; m.rotation.y = t * .8; m.rotation.x = t * .4; }
        else { m.material.color.copy(n.color); if (m.material.emissive) m.material.emissive.copy(n.color); m.material.opacity = n.op * appear; m.material.emissiveIntensity = .3 + (n === g.sel ? .5 : 0); }
        n.glow.position.copy(n.cur); n.glow.material.color.copy(n.color); n.glow.material.opacity = n.kind === 'pending' ? 0 : n.op * appear * (.5 + (pulse - 1) * 1.5 + (n === g.sel || n === g.hover ? .35 : 0)); n.glow.scale.setScalar(n.size * 7 * n.sc * pulse);
        n.hit.position.copy(n.cur);
        if (n.ring) { n.ring.position.copy(n.cur); n.ring.lookAt(camera.position); n.ring.material.opacity += ((g.layer === 'guard' ? n.op : 0) - n.ring.material.opacity) * k; n.ring.visible = n.ring.material.opacity > .02; }
        if (n.ddLabel) { n.ddLabel.position.copy(n.cur).add(tmp.set(0, n.size * n.sc + 4.5, 0)); n.ddLabel.material.opacity += ((g.layer === 'due' ? n.op : 0) - n.ddLabel.material.opacity) * k; n.ddLabel.visible = n.ddLabel.material.opacity > .02; }
        if (n.card) {
          const inHub = g.focusHub && n.hub.c.id === g.focusHub, near = camera.position.distanceTo(n.cur) < 105;
          const want = n.op > .4 && appear >= 1 && (inHub || near || n === g.sel) ? 1 : 0;
          n.cardOp += (want - n.cardOp) * k; n.card.material.opacity = n.cardOp; n.card.visible = n.cardOp > .02;
          n.card.position.copy(n.cur).add(tmp.set(0, n.size * n.sc + 6, 0));
        }
      });
      if (g.dome) { const on = g.layer === 'guard' ? 1 : 0; g.dome.material.opacity += (on * .45 - g.dome.material.opacity) * k; g.dome.rotation.y = t * .15; g.dome.visible = g.dome.material.opacity > .02; g.domeLabel.material.opacity += (on - g.domeLabel.material.opacity) * k; g.domeLabel.visible = g.domeLabel.material.opacity > .02; }
      // 허브
      Object.values(g.hubs).forEach(h => {
        const far = camera.position.distanceTo(h.pos) > 110, dimmed = g.focusHub && g.focusHub !== h.c.id;
        const want = g.sel ? (far ? .2 : 0) : ((far || g.focusHub === h.c.id) && !dimmed ? 1 : dimmed ? .25 : 0);   // 초점 중에는 주제 이름을 낮춰 겹침 방지
        h.label.material.opacity += (want - h.label.material.opacity) * k;
        h.halo.lookAt(camera.position); h.halo.material.opacity = (dimmed ? .08 : .25) + .12 * Math.sin(t * 1.6 + h.pos.x);
        h.glow.material.opacity = (dimmed ? .15 : .5) + .08 * Math.sin(t * 1.2 + h.pos.z);
        h.mesh.material.opacity = 1;
      });
      // 바퀴살(허브 → 자료)
      g.spokes.forEach(s => { const a = s.line.geometry.attributes.position.array, h = s.node.hub.pos, c = s.node.cur; a[0] = h.x; a[1] = h.y; a[2] = h.z; a[3] = c.x; a[4] = c.y; a[5] = c.z; s.line.geometry.attributes.position.needsUpdate = true; s.op += (s.tOp - s.op) * k; s.line.material.opacity = s.op * clamp01(intro - .6); });
      // 곡선 연결
      g.links.forEach(l => {
        const a = l.A.cur, b = l.B.cur; l.c = ctrlOf(a, b); l.a = a; l.b = b;
        const arr = l.line.geometry.attributes.position.array;
        for (let i = 0; i < 25; i++) { bez(a, l.c, b, i / 24, tmp2); arr[i * 3] = tmp2.x; arr[i * 3 + 1] = tmp2.y; arr[i * 3 + 2] = tmp2.z; }
        l.line.geometry.attributes.position.needsUpdate = true; l.line.geometry.computeBoundingSphere();
        l.op += (l.tOp - l.op) * k; l.line.material.opacity = l.op * lineIn;
      });
      // 연결 이유 라벨
      g.edgeLabels.forEach(e => { bez(e.l.a, e.l.c, e.l.b, .5, e.sp.position); e.sp.material.opacity += (1 - e.sp.material.opacity) * k; });
      // 흐르는 빛 입자
      if (g.partPts) {
        const pa = g.partPts.geometry.attributes.position.array, ca = g.partPts.geometry.attributes.color.array, gold = new THREE.Color(SPACE_C.flow);
        g.parts.forEach((pt, i) => {
          if (g.flow) pt.t = (pt.t + pt.sp * dt * (pt.lk.tOp > .5 ? 2.2 : 1)) % 1;
          bez(pt.lk.a, pt.lk.c, pt.lk.b, pt.t, tmp2); pa[i * 3] = tmp2.x; pa[i * 3 + 1] = tmp2.y; pa[i * 3 + 2] = tmp2.z;
          const v = (g.flow ? 1 : 0) * Math.min(1, pt.lk.op * 1.6) * lineIn * Math.sin(Math.PI * pt.t);
          ca[i * 3] = gold.r * v; ca[i * 3 + 1] = gold.g * v; ca[i * 3 + 2] = gold.b * v;
        });
        g.partPts.geometry.attributes.position.needsUpdate = true; g.partPts.geometry.attributes.color.needsUpdate = true;
      }
      dust.rotation.y = t * .01; dust.position.y = Math.sin(t * .2) * 3;
      controls.update(); renderer.render(scene, camera);
    })();
  }
  function destroySpace() {
    if (!G) return; cancelAnimationFrame(G.raf); G.ro && G.ro.disconnect(); G.offKey && G.offKey(); G.controls.dispose();
    G.scene.traverse(o => { o.geometry && o.geometry.dispose(); if (o.material) { o.material.map && o.material.map.dispose(); o.material.dispose(); } });
    G.renderer.dispose(); G = null;
  }

  /* =========================================================
     S12 새 문서
     ========================================================= */
  function draftFrom(srcIds) {
    const its = srcIds.map(item).filter(Boolean);
    if (!its.length) return '';
    return `## 정리\n${its.map((it, i) => `${it.summary[0]} ${it.summary[1] || ''} [${i + 1}]`).join('\n\n')}\n\n## 시사점\n${its.length > 1 ? `${its[0].title}과 ${its[1].title}을 함께 보면, ${its[0].tags[0]}와 ${its[1].tags[0]}가 이어진다 [1][2].` : `${its[0].tags.slice(0, 2).join(', ')}가 핵심이다 [1].`}`;
  }
  function pageDocs(arg, params) {
    let doc;
    if (arg === 'new') {
      const src = (params.get('src') || '').split(',').filter(id => item(id));
      doc = state.draft && state.draft.key === params.toString() ? state.draft : (state.draft = { id: 'new', key: params.toString(), title: src.length ? `${item(src[0]).title} 정리` : '새 문서', body: '', sources: src, isNew: true });
      state.sel.clear();
    } else doc = state.docs.find(d => d.id === arg) || state.docs[0];
    const cites = body => body.split('\n').map(l => l.startsWith('## ') ? `<h2>${esc(l.slice(3))}</h2>` : l.trim() ? `<p>${esc(l)}</p>` : '').join('')
      .replace(/\[(\d+)\]/g, (m, n) => { const s = doc.sources[n - 1]; return s ? `<a class="cite" href="#/item/${s}?tab=body">${n}</a>` : m; });
    const mode = state.docMode;
    const avail = state.items.filter(i => !doc.sources.includes(i.id) && i.kind !== 'mydoc');
    return `<div class="page wide"><div class="page-head"><div class="left"><h1>${ic('mydoc')}내 문서</h1><span class="badge">${state.docs.length}</span></div><a class="btn primary" href="#/docs/new">${ic('plus', 'sm')}새 문서</a></div>
      <div class="docs">
        <nav class="doc-list">${doc.isNew ? `<a class="on" href="#/docs/new?${esc(params.toString())}">${ic('edit', 'sm')}<span>${esc(doc.title)}<small>저장 전</small></span></a>` : ''}${state.docs.map(d => `<a class="${!doc.isNew && d.id === doc.id ? 'on' : ''}" href="#/docs/${d.id}">${ic('mydoc', 'sm')}<span>${esc(d.title)}<small>${fmtDate(d.updated, true)} · 근거 ${d.sources.length}</small></span></a>`).join('')}</nav>
        <section class="stack">
          <input class="title-edit" id="docTitle" value="${esc(doc.title)}" aria-label="문서 제목">
          <div class="row" style="justify-content:space-between"><div class="seg"><button class="${mode === 'edit' ? 'on' : ''}" data-dm="edit">${ic('edit', 'sm')}편집</button><button class="${mode === 'view' ? 'on' : ''}" data-dm="view">${ic('eye', 'sm')}보기</button></div>
            <div class="row"><button class="btn" id="aiDraft" ${doc.sources.length ? '' : 'disabled'}>${ic('sparkle', 'sm')}AI 초안</button><button class="btn primary" id="docSave">저장</button><button class="btn" id="docMd">${ic('download', 'sm')}md</button><button class="btn" data-toast="docx 내보내기 (시제품)">${ic('download', 'sm')}docx</button></div></div>
          ${mode === 'edit' ? `<textarea class="editor" id="docBody" placeholder="## 제목&#10;&#10;근거 번호는 [1]처럼">${esc(doc.body)}</textarea>` : `<article class="doc-preview">${doc.body ? cites(doc.body) : `<div class="empty">${ic('mydoc', 'xl')}</div>`}</article>`}
        </section>
        <aside class="stack"><div class="panel-title"><h3>근거 자료</h3><span class="badge">${doc.sources.length}</span></div>
          <div class="src-list stagger">${doc.sources.map((s, i) => { const it = item(s); return it ? `<div class="src"><span class="cite">${i + 1}</span>${thumb(it)}<a href="#/item/${it.id}?tab=body">${esc(it.title)}</a><button data-unsrc="${s}" aria-label="빼기">${ic('x', 'sm')}</button></div>` : ''; }).join('')}</div>
          <select class="input" id="addSrc" aria-label="근거 자료 추가"><option value="">+ 자료 추가</option>${avail.map(i => `<option value="${i.id}">${esc(i.title)}</option>`).join('')}</select>
          <span class="muted">${ic('shield', 'sm')} 가린 사본만 AI에 전달 · 원본 불변</span></aside>
      </div></div>`;
  }
  function bindDocs(arg) {
    const doc = arg === 'new' ? state.draft : (state.docs.find(d => d.id === arg) || state.docs[0]);
    const sync = () => { if ($('#docBody')) doc.body = $('#docBody').value; doc.title = $('#docTitle').value; };
    $$('[data-dm]').forEach(b => b.onclick = () => { sync(); state.docMode = b.dataset.dm; rerender(); });
    $('#aiDraft').onclick = () => { sync(); doc.body = (doc.body ? doc.body + '\n\n' : '') + draftFrom(doc.sources); state.docMode = 'view'; toast('초안 완성 · 근거 번호 포함', 'sparkle'); rerender(); };
    $('#docSave').onclick = () => {
      sync(); doc.updated = '2026-11-23T14:10';
      if (doc.isNew) {
        const id = 'd' + (++state.seq); state.docs.unshift({ id, title: doc.title, body: doc.body, sources: doc.sources.slice(), updated: doc.updated });
        const first = item(doc.sources[0]);
        state.items.push({ id, kind: 'mydoc', title: doc.title, cat: first ? first.cat : 'study', course: first && first.course, date: '2026-11-23T14:10', source: '내 문서', memo: '', summary: [doc.body.replace(/[#\[\]\d]/g, '').trim().slice(0, 60) || '새 문서'], tags: ['내문서'], blocks: doc.body.split(/\n{2,}/).map((p, i) => [`¶${i + 1}`, p.replace(/^## /, '')]), guard: [], deadlines: [], edited: [] });
        state.draft = null; toast('저장 · 자료에도 추가했어요'); location.hash = `#/docs/${id}`;
      } else toast('저장했어요');
    };
    $('#docMd').onclick = () => { sync(); const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([`# ${doc.title}\n\n${doc.body}\n\n---\n${doc.sources.map((s, i) => `[${i + 1}] ${item(s) ? item(s).title : s}`).join('\n')}`], { type: 'text/markdown' })); a.download = `${doc.title}.md`; a.click(); };
    $$('[data-unsrc]').forEach(b => b.onclick = () => { sync(); doc.sources = doc.sources.filter(s => s !== b.dataset.unsrc); rerender(); });
    $('#addSrc').onchange = e => { if (e.target.value) { sync(); doc.sources.push(e.target.value); rerender(); } };
  }

  /* =========================================================
     S07 학업 모드
     ========================================================= */
  const NOW_WEEK = 13;
  const weekCount = (c, w) => { const real = state.items.filter(i => i.course === c.id && i.week === w).length; if (c.missing.includes(w) || w > NOW_WEEK) return real; return real + 1 + Math.floor(seeded(c.id + w)() * 3); };
  function pageStudy(cid) {
    const c = course(cid) || D.courses[0], wk = state.studyWeek && state.studyWeek.c === c.id ? state.studyWeek.w : null, pack = D.studyPack[c.id];
    const wItems = wk ? state.items.filter(i => i.course === c.id && i.week === wk) : [];
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('study')}학업</h1><span class="badge">2026-2 · ${NOW_WEEK}주차</span></div><button class="btn" data-toast="시간표 스샷을 드롭하면 다시 읽어요" >${ic('calendar', 'sm')}시간표</button></div>
      <div class="course-tabs">${D.courses.map(x => `<button style="--cc:${x.color}" class="${x.id === c.id ? 'on' : ''}" data-course="${x.id}"><span class="dot"></span>${x.name}<span class="badge ${dday(x.exam) <= 14 ? 'warn' : ''}">D-${dday(x.exam)}</span></button>`).join('')}</div>
      <div class="panel" style="--cc:${c.color}">
        <div class="panel-title"><h2>${c.name}</h2><span class="row"><span class="muted">${c.prof} · ${c.time}</span>${c.missing.length ? `<span class="badge danger">빈 주차 ${c.missing.filter(w => w <= NOW_WEEK).join(', ')}</span>` : `<span class="badge guard">${ic('check')}빈 주차 없음</span>`}</span></div>
        <div class="weeks">${Array.from({ length: 16 }, (_, i) => i + 1).map(w => { const n = weekCount(c, w), miss = c.missing.includes(w) && w <= NOW_WEEK;
          return `<button class="wk ${miss ? 'miss' : ''} ${w > NOW_WEEK ? 'future' : ''} ${w === NOW_WEEK ? 'now' : ''} ${wk === w ? 'on' : ''}" data-week="${w}" aria-label="${w}주차 ${n}개"><span class="bars">${'<i></i>'.repeat(Math.min(n, 5))}</span>${w}</button>`; }).join('')}</div>
        ${wk ? `<div style="margin-top:var(--sp-4)">${wItems.length ? `<div class="cards">${wItems.map(cardHTML).join('')}</div>` : `<div class="empty">${c.missing.includes(wk) ? `${ic('drop', 'xl')}비어 있음` : `${ic('library', 'xl')}${weekCount(c, wk)}개 (시제품 데이터 일부)`}</div>`}</div>` : ''}
      </div>
      <div class="section-title">${ic('sparkle')}<h2>시험 대비 패키지</h2><span class="badge warn">D-${dday(c.exam)}</span></div>
      ${pack ? `<div class="pack">
        <div class="panel"><h3>주차별 요약</h3><ul class="week-notes">${pack.weeks.map(w => `<li class="${w[1] ? '' : 'miss'}"><b>${w[0]}주</b><span>${w[1] ? `${esc(w[1])} <a class="cite" href="#/item/${w[2]}" aria-label="원문">${ic('external')}</a>` : '자료 없음'}</span></li>`).join('')}</ul>
          <div class="row" style="margin-top:var(--sp-4)">${pack.concepts.map(x => `<span class="chip">${esc(x)}</span>`).join('')}</div></div>
        <div class="panel"><h3>예상 문제</h3><div style="margin-top:var(--sp-3)">${pack.questions.map((q, i) => `<details class="qa"><summary>${i + 1}. ${esc(q[0])}</summary><p>${esc(q[1])} <a class="cite" href="#/item/${q[2]}?tab=body" aria-label="원문">${ic('external')}</a></p></details>`).join('')}</div>
          <div class="row" style="margin-top:var(--sp-3)"><a class="btn primary" href="#/docs/new?src=${[...new Set(pack.questions.map(q => q[2]).concat(pack.weeks.filter(w => w[2]).map(w => w[2])))].join(',')}">${ic('mydoc', 'sm')}새 문서로</a><button class="btn" data-toast="10문제 더 (시제품)">${ic('sparkle', 'sm')}더 만들기</button></div></div>
      </div>` : `<div class="panel empty">${ic('sparkle', 'xl')}<button class="btn primary" id="mkPack">${ic('sparkle', 'sm')}패키지 만들기</button></div>`}</div>`;
  }
  function bindStudy(cid) {
    $$('[data-course]').forEach(b => b.onclick = () => { state.studyWeek = null; location.hash = '#/study/' + b.dataset.course; });
    $$('[data-week]').forEach(b => b.onclick = () => { const c = course(cid) || D.courses[0], w = +b.dataset.week; state.studyWeek = state.studyWeek && state.studyWeek.w === w && state.studyWeek.c === c.id ? null : { c: c.id, w }; rerender(); });
    const mk = $('#mkPack'); if (mk) mk.onclick = () => { mk.disabled = true; mk.innerHTML = `${ic('sparkle', 'sm')}만드는 중…`; setTimeout(() => toast('시제품은 경영정보시스템만 예시가 있어요', 'study'), 1200); };
  }

  /* =========================================================
     S08 할 일·기한
     ========================================================= */
  function pageTasks() {
    const all = agenda();
    const kakao = all.filter(e => e.src === 'kakao' && e.status === 'suggested');
    const radar = all.filter(e => e.src === 'radar' && e.status !== 'dismissed' && e.status !== 'done' && dday(e.at) >= 0);
    const groups = [['오늘', 0, 0], ['이번 주', 1, 7], ['이번 달', 8, 31], ['나중에', 32, 9999]];
    const todo = all.filter(e => e.status === 'accepted' || e.status === 'done');
    const start = new Date('2026-11-23T00:00:00');
    const cal = Array.from({ length: 7 }, (_, i) => { const d = new Date(start); d.setDate(d.getDate() + i); return d; });
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('clock')}할 일·기한</h1>${pendingCount() ? `<span class="badge brand">승인 대기 ${pendingCount()}</span>` : ''}</div><button class="btn" id="icsBtn">${ic('calendar', 'sm')}.ics</button></div>
      <div class="split"><section>
        <div class="section-title" style="margin-top:0">${ic('chat')}<h2>카톡에서</h2><span class="badge">${kakao.length}</span></div>
        <div class="stagger">${kakao.length ? kakao.map(t => `<div class="suggest"><div class="muted">${esc(t.room)} · ${esc(t.who)}</div><div class="bubble">${esc(t.quote)}</div>
          <input value="${esc(t.title)}" readonly data-title="${t.id}" aria-label="할 일 제목"><div class="when">${ic(D.DL[t.kind][0], 'sm')}${fmtDue(t.at)} · ${ddTxt(dday(t.at))}</div>
          <div class="row" style="margin-top:var(--sp-2)"><button class="btn sm good" data-ok="${t.id}">${ic('check', 'sm')}넣기</button><button class="btn sm icon" data-edit="${t.id}" aria-label="고치기">${ic('edit', 'sm')}</button><button class="btn sm ghost icon" data-no="${t.id}" aria-label="무시">${ic('x', 'sm')}</button><a class="btn sm ghost" href="#/item/${t.item}?tab=chat">${ic('chat', 'sm')}원본</a></div></div>`).join('') : `<div class="panel empty">${ic('check', 'xl')}</div>`}</div>
        <div class="section-title">${ic('clock')}<h2>기한 레이더</h2><span class="badge">${radar.length}</span></div>
        <div class="panel">${groups.map(([name, a, b]) => { const r = radar.filter(e => dday(e.at) >= a && dday(e.at) <= b); return r.length ? `<h3 style="margin:var(--sp-2) 0 0;color:var(--c-ink-3);font-size:var(--fs-sm)">${name}</h3>${r.map(e => dlRow(e, true)).join('')}` : ''; }).join('')}</div>
      </section>
      <section>
        <div class="section-title" style="margin-top:0">${ic('check')}<h2>할 일</h2><span class="badge">${todo.filter(e => e.status !== 'done').length}</span></div>
        <ul class="todo">${todo.map(e => `<li class="${e.status === 'done' ? 'done' : ''}"><input type="checkbox" data-done="${e.id}" ${e.status === 'done' ? 'checked' : ''} aria-label="완료"><div><div class="tt">${ic(D.DL[e.kind][0], 'sm')}${esc(e.src === 'radar' ? `${D.DL[e.kind][1]} · ${e.title}` : e.title)}</div><div class="muted">${fmtDue(e.at)} · ${ddTxt(dday(e.at))}</div></div><a class="btn sm ghost icon" href="#/item/${e.item}" aria-label="원본">${ic('external', 'sm')}</a></li>`).join('')}</ul>
        <div class="section-title">${ic('calendar')}<h2>11/23 – 11/29</h2></div>
        <div class="week-cal">${cal.map(d => { const evs = todo.filter(e => new Date(e.at).toDateString() === d.toDateString());
          return `<div class="d ${d.toDateString() === D.TODAY.toDateString() ? 'today' : ''}"><b>${d.getDate()} ${days[d.getDay()]}</b>${evs.map(e => `<div class="ev ${e.src === 'radar' ? 'dl' : ''}">${esc(e.src === 'radar' ? D.DL[e.kind][1] : e.title)}</div>`).join('')}</div>`; }).join('')}</div>
      </section></div></div>`;
  }
  function bindTasks() {
    bindAgenda();
    $$('[data-ok]').forEach(b => { const inp = $(`[data-title="${b.dataset.ok}"]`); if (inp) b.onclick = () => { const t = state.tasks.find(x => x.id === b.dataset.ok); t.title = inp.value; t.status = 'accepted'; toast('할 일에 넣었어요'); rerender(); }; });
    $$('[data-edit]').forEach(b => b.onclick = () => { const i = $(`[data-title="${b.dataset.edit}"]`); i.readOnly = false; i.focus(); i.select(); });
    $$('[data-done]').forEach(c => c.onchange = () => { setAgendaStatus(c.dataset.done, c.checked ? 'done' : 'accepted'); rerender(); });
    $('#icsBtn').onclick = () => {
      const ok = agenda().filter(e => e.status === 'accepted'), pad = n => String(n).padStart(2, '0');
      const f = iso => { const d = new Date(iso); return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}T${pad(d.getHours())}${pad(d.getMinutes())}00`; };
      const ics = ['BEGIN:VCALENDAR', 'VERSION:2.0', 'PRODID:-//DropMyInfo//prototype//KO', ...ok.flatMap(e => ['BEGIN:VEVENT', `UID:${e.id.replace('#', '-')}@dropmyinfo.local`, `DTSTART:${f(e.at)}`, `SUMMARY:${e.src === 'radar' ? D.DL[e.kind][1] + ' · ' + e.title : e.title}`, 'END:VEVENT']), 'END:VCALENDAR'].join('\r\n');
      const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([ics], { type: 'text/calendar' })); a.download = 'drop-my-info.ics'; a.click(); toast(`일정 ${ok.length}개 내보냄`, 'calendar');
    };
  }

  /* =========================================================
     S09 보관함
     ========================================================= */
  function pageVault() {
    if (!state.vaultOpen) return `<div class="page"><div class="vault-lock panel">${ic('lock', 'xl')}<h1>보관함</h1>
      <div class="pin-dots" id="pinDots">${'<i></i>'.repeat(4)}</div>
      <div class="pad">${[1, 2, 3, 4, 5, 6, 7, 8, 9, '', 0, 'del'].map(k => k === '' ? '<span></span>' : `<button data-k="${k}" aria-label="${k === 'del' ? '지우기' : k}">${k === 'del' ? ic('back') : k}</button>`).join('')}</div>
      <span class="muted">시제품 PIN 0000</span></div></div>`;
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('lock')}보관함</h1><span class="badge guard">${ic('shield')}AI 전송 0회</span><span class="badge">${ic('clock')}5분 후 잠김</span></div><button class="btn" id="lockBtn">${ic('lock', 'sm')}잠그기</button></div>
      <div class="cards">${D.vaultItems.map(v => `<div class="card" style="--cat:var(--c-danger)"><span class="ear"></span>${thumb({ ...v, tags: [] }, 'th-blur')}
        <div class="body"><div class="title">${esc(v.title)}</div><div class="badges">${v.found.map(f => `<span class="badge danger">${esc(f)}</span>`).join('')}<span class="date">${fmtDate(v.date)}</span></div></div></div>`).join('')}</div></div>`;
  }
  function bindVault() {
    if (state.vaultOpen) { $('#lockBtn').onclick = () => { state.vaultOpen = false; rerender(); toast('잠갔어요', 'lock'); }; return; }
    $$('[data-k]').forEach(b => b.onclick = () => {
      const k = b.dataset.k; state.pin = k === 'del' ? state.pin.slice(0, -1) : (state.pin + k).slice(0, 4);
      $$('#pinDots i').forEach((d, i) => d.classList.toggle('f', i < state.pin.length));
      if (state.pin.length < 4) return;
      if (state.pin === '0000') { state.vaultOpen = true; state.pin = ''; clearTimeout(state.vaultTimer); state.vaultTimer = setTimeout(() => { state.vaultOpen = false; if (parseHash().route === 'vault') rerender(); }, 300000); rerender(); }
      else { const d = $('#pinDots'); d.classList.add('err'); state.pin = ''; setTimeout(() => { d.classList.remove('err'); $$('#pinDots i').forEach(x => x.classList.remove('f')); }, 350); }
    });
  }

  /* =========================================================
     S10 설정
     ========================================================= */
  function pageSettings() {
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('settings')}설정</h1><span class="badge">${ic('container')}Docker · 내 PC</span></div><a class="btn" href="#/design">${ic('palette', 'sm')}디자인 시스템</a></div>
      <div class="settings">
        <section class="panel"><div class="panel-title"><h2>${ic('chip')}AI 연결</h2><span class="ai-badge ${state.aiWait ? 'wait' : ''}"><span class="dot"></span>${state.aiWait ? 'AI 대기' : 'Claude Pro 구독'}</span></div>
          <div class="stat-row"><div class="stat"><b>38</b><span>오늘</span></div><div class="stat"><b>${state.aiWait ? 1 : 0}</b><span>대기</span></div><div class="stat"><b>₩0</b><span>API 요금</span></div></div>
          <div class="field"><label for="cap">시간당 상한 <b id="capV">40</b>회</label><input type="range" id="cap" min="10" max="120" value="40" style="padding:0;min-height:0"></div>
          <div class="row" style="margin-top:var(--sp-3)"><span class="badge">${ic('key')}토큰 위치: ai-gateway 컨테이너</span><button class="btn sm" id="simWait">${state.aiWait ? '정상으로' : '한도 상황 보기'}</button></div></section>
        <section class="panel"><div class="panel-title"><h2>${ic('shield')}프라이버시 가드</h2></div>
          <ul class="toggles">${['주민등록번호', '외국인등록번호', '계좌번호', '카드번호', '전화번호', '이메일', '학번', '주소', '얼굴'].map(x => `<li><label><input type="checkbox" checked> ${x}</label></li>`).join('')}</ul>
          <div class="field" style="margin-top:var(--sp-3)"><label for="ban">금지어</label><div class="input-icon">${ic('ban')}<input class="input" id="ban" value="엄마, 병원"></div></div></section>
        <section class="panel" style="grid-column:1/-1"><div class="panel-title"><h2>${ic('send')}외부 전송 기록</h2></div>
          <table class="log"><thead><tr><th>시각</th><th>자료</th><th>형태</th><th>가림</th></tr></thead><tbody>${D.sendLog.map(r => `<tr><td>${r[0]}</td><td>${esc(r[1])}</td><td>${r[2]}</td><td>${r[3] ? `<span class="badge guard">${ic('shield')}${r[3]}</span>` : '—'}</td></tr>`).join('')}</tbody></table></section>
        <section class="panel"><div class="panel-title"><h2>${ic('clock')}알림 시점</h2></div>
          <dl class="kv">${[['renew', '갱신 통보', 30], ['flag', '마감', 3], ['ticket', '유효기간', 7], ['receipt', '보증 종료', 14], ['book', '반납', 2]].map(([i, k, v]) => `<dt>${ic(i, 'sm')}${k}</dt><dd><input class="input" type="number" value="${v}" style="width:72px;min-height:30px"> 일 전</dd>`).join('')}</dl></section>
        <section class="panel"><div class="panel-title"><h2>${ic('disk')}저장·백업</h2></div>
          <div class="meter" style="margin-bottom:var(--sp-2)"><i style="width:23%"></i></div><span class="muted">원본 9.8 GB · 색인 1.4 GB · 매일 04:00 백업</span>
          <div class="row" style="margin-top:var(--sp-3)"><button class="btn sm" data-toast="zip: 원본 + JSON + md (시제품)">${ic('download', 'sm')}전체 내보내기</button><a class="btn sm" href="#/notion">${ic('import', 'sm')}노션 가져오기</a></div>
          <div class="row" style="margin-top:var(--sp-4)"><div class="qr" aria-label="폰 접속 QR">${ic('qr')}</div><div><b class="row">${ic('phone', 'sm')}폰 접속</b><div class="muted">Tailscale · my-pc.tail-net.ts.net:8080</div></div></div></section>
      </div></div>`;
  }
  function bindSettings() { $('#cap').oninput = e => $('#capV').textContent = e.target.value; $('#simWait').onclick = () => { state.aiWait = !state.aiWait; rerender(); }; }

  /* =========================================================
     S11 노션 가져오기
     ========================================================= */
  function pageNotion() {
    const s = state.notionStep, steps = ['zip', '미리보기', '가져오기', '완료'];
    const body = s === 1 ? `<div class="big-drop">${ic('import', 'xl')}<h2>노션 내보내기 zip</h2><div class="row"><button class="btn primary" id="nPick">${ic('play', 'sm')}예시 zip</button><button class="btn" data-toast="토큰은 서버에만 저장 (다음 버전)">${ic('key', 'sm')}API 연결</button></div></div>`
      : s === 2 ? `<div class="settings"><div class="panel"><div class="panel-title"><h2>Export-2f81c.zip</h2></div><div class="row" style="margin-bottom:var(--sp-3)"><span class="badge">${ic('doc')}128</span><span class="badge">${ic('database')}DB 3</span><span class="badge">${ic('photo')}46</span></div>
          <div class="tree"><div>${ic('folder', 'sm')}학교</div><div class="sub">${ic('doc', 'sm')}2026-1 수업 노트 · 34</div><div class="sub">${ic('database', 'sm')}과제 관리 · 22행</div><div>${ic('folder', 'sm')}개인</div><div class="sub">${ic('database', 'sm')}독서 기록 · 18행</div><div class="sub">${ic('doc', 'sm')}여행 계획 · 9</div><div class="sub">${ic('database', 'sm')}가계부 · 40행</div></div></div>
        <div class="panel"><div class="panel-title"><h2>옵션</h2></div><ul class="toggles" style="grid-template-columns:1fr"><li><label><input type="checkbox" checked> 경로 → 태그</label></li><li><label><input type="checkbox" checked> AI 다시 정리</label></li><li><label><input type="checkbox" checked> 가드 거치기</label></li><li><label><input type="checkbox"> 관계 속성 (API)</label></li></ul>
          <button class="btn primary" id="nGo" style="margin-top:var(--sp-4)">128개 가져오기</button></div></div>`
      : s === 3 ? `<div class="panel"><h2><span id="nPct">0</span>%</h2><div class="progress"><i id="nBar"></i></div><span class="muted" id="nNow">…</span></div>`
      : `<div class="panel"><h2 class="row">${ic('check')}126개 완료</h2><ul class="fail-list"><li>${ic('lock', 'sm')}여행 계획/교토 지도.pdf — 암호 PDF</li><li>${ic('ban', 'sm')}가계부/첨부.heic — 손상</li></ul><div class="row"><a class="btn primary" href="#/library?src=notion">${ic('library', 'sm')}보기</a><button class="btn" id="nAgain">다시</button></div></div>`;
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('import')}노션 가져오기</h1></div></div><ol class="steps-h">${steps.map((x, i) => `<li class="${i + 1 < s ? 'done' : i + 1 === s ? 'on' : ''}">${i + 1}. ${x}</li>`).join('')}</ol>${body}</div>`;
  }
  function bindNotion() {
    const p = $('#nPick'); if (p) p.onclick = () => { state.notionStep = 2; rerender(); };
    const g = $('#nGo'); if (g) g.onclick = () => { state.notionStep = 3; rerender(); let v = 0; const nm = ['수업 노트', '과제 관리', '독서 기록', '여행 계획', '가계부'];
      const t = setInterval(() => { v = Math.min(100, v + 4 + Math.random() * 6); if ($('#nBar')) { $('#nBar').style.width = v + '%'; $('#nPct').textContent = Math.round(v); $('#nNow').textContent = `${nm[Math.min(4, Math.floor(v / 20))]} · 가드 → AI 정리`; }
        if (v >= 100) { clearInterval(t); setTimeout(() => { state.notionStep = 4; if (parseHash().route === 'notion') rerender(); }, 400); } }, 240); };
    const a = $('#nAgain'); if (a) a.onclick = () => { state.notionStep = 1; rerender(); };
  }

  /* =========================================================
     S13 디자인 시스템 (구현 기준)
     ========================================================= */
  const TOKENS = {
    '바탕·글자': ['--c-paper', '--c-surface', '--c-surface-2', '--c-raise', '--c-line', '--c-ink', '--c-ink-2', '--c-ink-3'],
    '강조': ['--c-brand', '--c-brand-soft', '--c-marker', '--c-night'],
    '상태': ['--c-guard', '--c-guard-soft', '--c-warn', '--c-warn-soft', '--c-danger', '--c-danger-soft'],
    '카테고리': ['--cat-study', '--cat-team', '--cat-work', '--cat-design', '--cat-life', '--cat-travel']
  };
  function pageDesign() {
    const cs = getComputedStyle(document.documentElement), v = t => cs.getPropertyValue(t).trim();
    const demo = item('n8');
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('palette')}디자인 시스템</h1><span class="badge brand">구현 기준</span></div><span class="muted">styles.css :root · icons.js</span></div>
      ${Object.entries(TOKENS).map(([gname, list]) => `<div class="section-title"><h2>${gname}</h2></div><div class="ds-grid">${list.map(t => `<div class="swatch"><i style="background:var(${t})"></i><div><b>${t.replace('--', '')}</b><br><code>${v(t)}</code></div></div>`).join('')}</div>`).join('')}
      <div class="section-title"><h2>아이콘</h2><span class="muted">24 격자 · 선 1.6 · 둥근 끝</span></div>
      <div class="icons-grid">${Object.keys(ICONS).map(n => `<div class="icon-cell">${ic(n)}${n}</div>`).join('')}</div>
      <div class="section-title"><h2>간격 · 둥글기 · 글자 · 움직임</h2></div><div class="panel">
        <div class="ds-row"><span class="muted">간격</span>${['--sp-1', '--sp-2', '--sp-3', '--sp-4', '--sp-5', '--sp-6', '--sp-8', '--sp-10'].map(t => `<span class="row"><span class="sp-bar" style="width:var(${t})"></span><code>${t.slice(2)} ${v(t)}</code></span>`).join('')}</div>
        <div class="ds-row"><span class="muted">둥글기</span>${['--r-xs', '--r-sm', '--r-md', '--r-lg', '--r-pill'].map(t => `<span class="row"><span class="r-box" style="border-radius:var(${t})"></span><code>${t.slice(2)}</code></span>`).join('')}</div>
        <div class="ds-row"><span class="muted">글자</span>${['--fs-xs', '--fs-sm', '--fs-md', '--fs-lg', '--fs-xl', '--fs-2xl'].map(t => `<span style="font-size:var(${t})">가 <code>${t.slice(2)} ${v(t)}</code></span>`).join('')}</div>
        <div class="ds-row"><span class="muted">서체</span><span style="font-family:var(--font-display);font-size:var(--fs-xl);font-weight:700">Hahmlet 제목</span><span>IBM Plex Sans KR 본문</span><mark>형광펜 근거</mark></div>
        <div class="ds-row"><span class="muted">움직임</span><code>--ease ${v('--ease')}</code><code>--dur-page ${v('--dur-page')}</code><span class="muted">화면 전환: 이전 화면 흐려지며 축소 → 새 화면 블러가 풀리며 위로 · 상단 골드 선 · 메뉴 표시 이동</span></div></div>
      <div class="section-title"><h2>컴포넌트</h2></div><div class="panel">
        <div class="ds-row"><span class="muted">Button</span><button class="btn primary">${ic('upload', 'sm')}primary</button><button class="btn">secondary</button><button class="btn ghost">ghost</button><button class="btn good">${ic('check', 'sm')}good</button><button class="btn sm">sm</button><button class="btn" disabled>disabled</button><button class="icon-btn">${ic('plus', 'sm')}</button></div>
        <div class="ds-row"><span class="muted">Chip</span><button class="chip on">선택</button><button class="chip">${ic('doc', 'sm')}필터</button><span class="chip q">${ic('search', 'sm')}해석<button>${ic('x', 'sm')}</button></span><span class="tag">태그</span></div>
        <div class="ds-row"><span class="muted">Badge</span><span class="badge guard">${ic('shield')}가림</span><span class="badge warn">${ic('clock')}D-3</span><span class="badge danger">빈 주차</span><span class="badge brand">${ic('check')}</span><span class="badge course" style="background:var(--cat-study)">MIS 9주</span><span class="badge edited">${ic('edit')}</span><span class="badge kakao">${ic('chat')}</span></div>
        <div class="ds-row"><span class="muted">Segmented · Tabs</span><div class="seg"><button class="on">3D 공간</button><button>2D 지도</button></div><div class="tabs" style="margin:0;border:0"><button class="on"><span class="num">1</span>원본</button><button><span class="num">2</span>본문</button></div></div>
        <div class="ds-row"><span class="muted">Field</span><div class="input-icon" style="width:220px">${ic('link')}<input class="input" placeholder="링크"></div><select class="input" style="width:160px"><option>수업·학습</option></select><button class="btn sm" data-toast="토스트 예시">Toast</button></div>
        <div class="ds-row"><span class="muted">차별화 마커</span><span class="badge guard">${ic('shield')}가드</span><span class="badge course" style="background:var(--cat-study)">${ic('study')}학업</span><span class="badge kakao">${ic('chat')}카톡</span><span class="badge warn">${ic('clock')}기한</span></div>
      </div>
      <div class="section-title"><h2>IndexCard · ResultRow · 기한 줄</h2></div>
      <div class="split"><div class="cards" style="grid-template-columns:repeat(2,1fr)">${cardHTML(demo)}${cardHTML(item('n10'))}</div>
        <div class="stack"><div class="res" style="--cat:${cat(demo.cat).color}"><input type="checkbox">${thumb(demo)}<div><a class="t">${esc(demo.title)}</a><div class="why"><span class="loc">${ic('pin', 'sm')}¶1</span>30년 된 동네 빵집이 로고와 패키지를 바꾼 <mark>브랜드</mark> 리뉴얼 <mark>사례</mark></div></div><div class="score">관련도<div class="meter"><i style="width:90%"></i></div></div></div>
          <div class="panel">${dlRow(agenda().find(e => e.id === 'n10#0'), true)}${dlRow(agenda().find(e => e.id === 't4'), true)}</div></div></div></div>`;
  }
  function pageMore() {
    return `<div class="page"><div class="page-head"><div class="left"><h1>${ic('more')}더보기</h1></div></div><div class="examples stagger">${[['jobs', 'pending', '처리 현황'], ['space', 'space', '내 자료 공간'], ['docs', 'mydoc', '내 문서'], ['study', 'study', '학업'], ['vault', 'lock', '보관함'], ['notion', 'import', '노션 가져오기'], ['settings', 'settings', '설정'], ['design', 'palette', '디자인 시스템']].map(x => `<button data-go="${x[0]}">${ic(x[1])}${x[2]}</button>`).join('')}</div></div>`;
  }

  /* ---------- 라우터 + 화면 전환 ---------- */
  function parseHash() {
    const h = location.hash.replace(/^#\/?/, '') || 'home', [path, qs] = h.split('?'), parts = path.split('/');
    return { route: parts[0] || 'home', arg: parts[1], params: new URLSearchParams(qs || '') };
  }
  const navKey = r => ({ item: 'library' }[r] || r);
  const go = (route, params) => { location.hash = '#/' + route + (params ? '?' + new URLSearchParams(params).toString() : ''); };
  const rerender = () => render(true);
  function paint(keep) {
    const { route, arg, params } = parseHash(), scroll = main.scrollTop;
    destroySpace();
    renderNav(navKey(route));
    const P = {
      home: () => [pageHome(), bindHome], jobs: () => [pageJobs(), bindJobs], library: () => [pageLibrary(params), bindLibrary], item: () => [pageItem(arg, params), () => bindItem(arg, params)],
      search: () => [pageSearch(params), () => bindSearch(params)], space: () => [pageSpace(params), () => initSpace(params)], docs: () => [pageDocs(arg, params), () => bindDocs(arg)],
      study: () => [pageStudy(arg || 'mis'), () => bindStudy(arg || 'mis')], tasks: () => [pageTasks(), bindTasks], vault: () => [pageVault(), bindVault],
      settings: () => [pageSettings(), bindSettings], notion: () => [pageNotion(), bindNotion], design: () => [pageDesign(), () => {}], more: () => [pageMore(), () => $$('[data-go]').forEach(b => b.onclick = () => go(b.dataset.go))]
    };
    const [html, bind] = (P[route] || P.home)();
    main.innerHTML = html; bind();
    $$('[data-toast]', main).forEach(b => b.addEventListener('click', () => toast(b.dataset.toast, 'check')));
    main.scrollTop = keep ? scroll : 0;
    if (route !== 'search') $('#searchInput').value = '';
  }
  // 같은 화면 안의 상태 변경은 즉시, 다른 화면으로 갈 때만 전환 연출
  let lastRoute = null;
  function render(keep) {
    const key = location.hash.split('?')[0];
    const routeChanged = !keep && key !== lastRoute;
    lastRoute = key;
    if (!routeChanged || reduceMotion) { paint(keep); return; }
    const line = $('#routeLine'); line.classList.remove('go'); void line.offsetWidth; line.classList.add('go');
    main.classList.remove('enter', 'page-in');
    const after = () => { void main.offsetWidth; main.classList.add('enter'); clearTimeout(render.t); render.t = setTimeout(() => main.classList.remove('enter', 'page-in'), 1100); };
    if (document.startViewTransition && !document.hidden) {
      let painted = false;
      const vt = document.startViewTransition(() => { paint(false); painted = true; after(); });
      [vt.ready, vt.updateCallbackDone].forEach(p => p.catch(() => {}));
      vt.finished.catch(() => {}).finally(() => { if (!painted) { paint(false); after(); } });   // 전환이 취소돼도 화면은 반드시 그린다
    } else { paint(false); main.classList.add('page-in'); after(); }
  }
  window.addEventListener('hashchange', () => render(false));
  window.addEventListener('resize', () => renderNav(navKey(parseHash().route)));

  $('#searchForm').addEventListener('submit', e => { e.preventDefault(); const q = $('#searchInput').value.trim(); state.sel.clear(); go('search', q ? { q } : null); });
  window.addEventListener('keydown', e => { if (e.key === '/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName) && !document.activeElement.isContentEditable) { e.preventDefault(); $('#searchInput').focus(); } });
  $('#aiBadge').onclick = () => go('settings');
  $('#dropOverlay').innerHTML = `<div class="ring">${ic('drop')}</div>`;
  $('#searchIco').outerHTML = ic('search');
  render(false);
  if (API && state.queue.some(q => q.state === 'run' || q.state === 'wait')) pollJobs();
})();
