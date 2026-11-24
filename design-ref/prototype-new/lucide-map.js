/* 아이콘을 Lucide(ISC 라이선스, https://lucide.dev)로 교체한다.
   Lucide의 도형을 path 문자열 하나로 바꿔 DMI_ICONS에 덮어쓴다.
   그래서 ic()와 3D 공간(Canvas Path2D)이 지금 방식 그대로 쓸 수 있다.
   CDN을 못 불러오면 icons.js의 기존 아이콘이 그대로 남는다. */
(function () {
  if (!window.lucide) return;
  const MAP = {
    drop: 'droplet', upload: 'upload', library: 'layout-dashboard', space: 'waypoints', doc: 'file-text', mydoc: 'file-pen',
    edit: 'pencil', study: 'graduation-cap', clock: 'clock', cal: 'calendar-clock', lock: 'lock', import: 'archive',
    settings: 'settings', search: 'search', more: 'ellipsis', shield: 'shield-check', chat: 'message-square', check: 'check',
    x: 'x', trash: 'trash-2', download: 'download', external: 'external-link', link: 'link', play: 'square-play',
    photo: 'image', shot: 'scan', frame: 'instagram', sheet: 'sheet', text: 'notebook-text', flag: 'flag',
    hourglass: 'hourglass', renew: 'refresh-cw', receipt: 'receipt', ticket: 'ticket', book: 'book-open', calendar: 'calendar',
    sparkle: 'sparkles', spark: 'sparkles', plus: 'plus', minus: 'minus', fit: 'maximize', rotate: 'rotate-3d',
    back: 'arrow-left', enter: 'corner-down-left', layers: 'layers', grid: 'layout-grid', list: 'list', eye: 'eye',
    pin: 'pin', history: 'history', palette: 'palette', user: 'user', building: 'building-2', tag: 'tag',
    phone: 'smartphone', database: 'database', send: 'send', key: 'key-round', ban: 'ban', hash: 'hash',
    compass: 'compass', container: 'container', pause: 'pause', pending: 'loader', copy: 'copy', bulb: 'lightbulb',
    disk: 'save', chip: 'cpu', folder: 'folder', qr: 'qr-code', merge: 'merge', inbox: 'inbox'
  };
  const n = v => Number(v || 0);
  const ellipse = (cx, cy, rx, ry) => `M${cx - rx} ${cy}a${rx} ${ry} 0 1 0 ${2 * rx} 0a${rx} ${ry} 0 1 0 ${-2 * rx} 0`;
  function rect(a) {
    const x = n(a.x), y = n(a.y), w = n(a.width), h = n(a.height), r = n(a.rx || a.ry);
    if (!r) return `M${x} ${y}h${w}v${h}h${-w}Z`;
    return `M${x + r} ${y}h${w - 2 * r}a${r} ${r} 0 0 1 ${r} ${r}v${h - 2 * r}a${r} ${r} 0 0 1 ${-r} ${r}h${2 * r - w}a${r} ${r} 0 0 1 ${-r} ${-r}v${2 * r - h}a${r} ${r} 0 0 1 ${r} ${-r}Z`;
  }
  function toPath([tag, a]) {
    if (tag === 'path') return a.d[0] === 'm' ? 'M0 0' + a.d : a.d; // 상대 좌표로 시작하면 원점을 기준으로
    if (tag === 'circle') return ellipse(n(a.cx), n(a.cy), n(a.r), n(a.r));
    if (tag === 'ellipse') return ellipse(n(a.cx), n(a.cy), n(a.rx), n(a.ry));
    if (tag === 'rect') return rect(a);
    if (tag === 'line') return `M${a.x1} ${a.y1}L${a.x2} ${a.y2}`;
    if (tag === 'polyline') return `M${a.points}`;
    if (tag === 'polygon') return `M${a.points}Z`;
    return '';
  }
  const pascal = s => s.split('-').map(p => p.charAt(0).toUpperCase() + p.slice(1)).join('');
  const missing = [];
  for (const name in MAP) {
    const node = lucide.icons[pascal(MAP[name])];
    if (!node) { missing.push(name); continue; }
    const kids = typeof node[0] === 'string' ? node[2] : node;
    window.DMI_ICONS[name] = kids.map(toPath).join(' ');
    delete (window.DMI_ICON_FILLS || {})[name]; // 속 채움 없이 선만
  }
  window.DMI_ICON_FILLS = {};
  window.DMI_LUCIDE_MISSING = missing;
})();
