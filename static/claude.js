(function () {
  'use strict';
  var $ = function (s) { return document.querySelector(s); };
  var NS = 'http://www.w3.org/2000/svg';
  var esc = function (s) { return String(s == null ? '' : s).replace(/[&<>"']/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]; }); };

  function api(method, url, body) {
    var opt = { method: method, credentials: 'same-origin', headers: { 'x-bt': '1' } };
    if (body !== undefined) { opt.headers['Content-Type'] = 'application/json'; opt.body = JSON.stringify(body); }
    return fetch(url, opt).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (j) {
        if (!r.ok) { var e = new Error(j.detail || ('Lỗi ' + r.status)); e.status = r.status; throw e; }
        return j;
      });
    });
  }

  // tabs
  document.querySelectorAll('.tabs button').forEach(function (b) {
    b.addEventListener('click', function () {
      document.querySelectorAll('.tabs button').forEach(function (x) { x.classList.remove('on'); });
      document.querySelectorAll('.panel').forEach(function (x) { x.classList.remove('on'); });
      b.classList.add('on'); $('#' + b.dataset.tab).classList.add('on');
      if (b.dataset.tab === 'map') loadMap();
      if (b.dataset.tab === 'verify') loadVerify();
    });
  });

  // ---------------- chat
  var ctx = {}, busy = false;
  function push(cls, title, text, extra) {
    var d = document.createElement('div'); d.className = 'msg ' + cls;
    d.innerHTML = (title ? '<b>' + esc(title) + '</b>' : '') + esc(text || '') + (extra ? '<small>' + esc(extra) + '</small>' : '');
    $('#log').appendChild(d); $('#log').scrollTop = $('#log').scrollHeight;
  }
  function ask(q) {
    if (!q.trim() || busy) return; busy = true;
    push('me', '', q); $('#q').value = '';
    api('POST', '/api/claude/chat', { q: q, mode: $('#mode').value, ctx: ctx }).then(function (r) {
      var extra = [r.source, r.handledBy, r.resolved ? 'đã trả lời' : 'chưa có câu trả lời'].filter(Boolean).join(' · ');
      push('bot', r.title || 'Trợ lý', r.text || '', extra);
      if (r.ctx) ctx = r.ctx;
      (r.related || []).forEach(function (x) { push('bot', x.title, x.text, x.source || ''); });
    }).catch(function (e) { push('bot', 'Lỗi', e.message); }).then(function () { busy = false; });
  }
  $('#ask').addEventListener('submit', function (e) { e.preventDefault(); ask($('#q').value); });
  $('#clear').addEventListener('click', function () { ctx = {}; $('#log').innerHTML = ''; });
  var rec = null, recOn = false;
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SR) { $('#rec').disabled = true; $('#rec').title = 'Trình duyệt không hỗ trợ nhập giọng nói'; }
  $('#rec').addEventListener('click', function () {
    if (!SR) return;
    if (recOn && rec) { rec.stop(); return; }
    rec = new SR(); rec.lang = 'vi-VN'; rec.interimResults = false;
    rec.onresult = function (ev) { $('#q').value = ev.results[0][0].transcript; };
    rec.onend = function () { recOn = false; $('#rec').textContent = '🎤'; };
    rec.onerror = function () { push('bot', 'Giọng nói', 'Không nhận được giọng nói từ trình duyệt; hãy nhập văn bản.'); };
    rec.start(); recOn = true; $('#rec').textContent = '⏹';
  });

  // ---------------- home / login
  function refreshSession() {
    return api('GET', '/api/claude/home').then(function (h) {
      $('#mode').disabled = !(h.role === 'staff' || h.role === 'admin');
      $('#who').textContent = h.role === 'guest' ? 'Khách' : h.identity + (h.role === 'admin' ? ' (quản trị)' : '');
      $('#adminBody').hidden = h.role !== 'admin'; $('#loginBox').hidden = h.role === 'admin';
      $('#autoState').textContent = h.autoConfirmEnabled ? 'Tự xác nhận đang BẬT (BVBT_AI_AUTO_CONFIRM=1).' : 'Tự xác nhận đang TẮT (mặc định). Đặt BVBT_AI_AUTO_CONFIRM=1 để cho phép ghi nhận sau khi bệnh viện duyệt.';
      if (h.role === 'admin') { loadAdmin(); loadAdapters(); }
    });
  }
  $('#login').addEventListener('submit', function (e) {
    e.preventDefault();
    api('POST', '/api/login', { name: $('#lu').value, pw: $('#lp').value }).then(function () { $('#lp').value = ''; return refreshSession(); })
      .catch(function (er) { alert(er.message); });
  });

  // ---------------- admin
  var snap = null;
  function loadAdmin() {
    api('GET', '/api/claude/admin').then(function (s) { snap = s; renderAdmin(); }).catch(function (e) { alert(e.message); });
  }
  function renderAdmin() {
    var a = snap.analytics;
    $('#stats').innerHTML = [
      ['Tổng câu hỏi (30 ngày)', a.total], ['Tỷ lệ trả lời', Math.round(a.resolvedRate * 100) + '%'],
      ['Độ trễ TB', a.avgLatencyMs + ' ms'], ['Mục tri thức', snap.kb.length], ['Tuyến đường', snap.edges.length],
      ['Quy trình đã duyệt', snap.procedures.filter(function (p) { return p.approved; }).length + '/' + snap.procedures.length],
      ['MongoDB', snap.mongo && snap.mongo.connected ? 'đã nối · ' + Object.keys(snap.mongo.counts).length + ' bộ sưu tập' : 'chưa nối']
    ].map(function (x) { return '<div class="card"><b>' + esc(x[1]) + '</b>' + esc(x[0]) + '</div>'; }).join('');

    var mg = $('#mongoNote'); if (mg) mg.textContent = snap.mongo ? (snap.mongo.connected ? 'Kho tri thức lưu trong MongoDB ' + snap.mongo.database + ' tại ' + snap.mongo.url + ': ' + JSON.stringify(snap.mongo.counts) : 'MongoDB chưa nối: ' + snap.mongo.error) : '';
    $('#kbList').innerHTML = snap.kb.map(function (d) {
      return '<div class="item"><div><b>' + esc(d.title) + '</b> ' + (d.sample ? '<span class="tag warn">mẫu</span>' : '<span class="tag">đã duyệt</span>') +
        '<div class="muted">' + esc(d.source_label) + ' · ' + esc(d.audience) + ' · ' + esc(d.keywords.join(', ')) + '</div></div>' +
        '<button data-del-kb="' + esc(d.id) + '">Xoá</button></div>';
    }).join('') || '<p class="muted">Chưa có mục nào.</p>';

    $('#procList').innerHTML = snap.procedures.map(function (p) {
      return '<div class="item"><div><b>' + esc(p.title) + '</b> <span class="muted">(' + p.steps + ' bước)</span></div>' +
        '<label><input type="checkbox" data-proc="' + esc(p.id) + '" ' + (p.approved ? 'checked' : '') + '/> Duyệt hiển thị</label></div>';
    }).join('');

    var ana = a.byIntent.map(function (i) { return '<div class="item"><span>' + esc(i.intent) + '</span><span>' + i.count + ' câu · ' + i.resolved + ' trả lời được</span></div>'; }).join('');
    ana += '<h4>Câu chưa trả lời được (băm ẩn danh)</h4>' + (a.unanswered.map(function (u) {
      return '<div class="item"><span><code>' + esc(u.questionHash) + '</code> <span class="muted">' + esc(u.day) + ' · ' + esc(u.mode) + ' · ' + esc(u.intent) + '</span></span><span>' + u.count + ' lần</span></div>';
    }).join('') || '<p class="muted">Không có.</p>');
    $('#ana').innerHTML = ana;

    fill($('#from'), snap.nodes); fill($('#to'), snap.nodes); fill($('#nf'), snap.nodes); fill($('#nt'), snap.nodes);
  }
  function fill(sel, nodes) {
    var v = sel.value; sel.innerHTML = nodes.map(function (n) { return '<option value="' + esc(n.id) + '">' + esc(n.label) + '</option>'; }).join('');
    if (v) sel.value = v;
  }
  document.addEventListener('click', function (e) {
    var t = e.target; if (!t || !t.dataset) return;
    if (t.dataset.delKb) { if (confirm('Xoá mục tri thức này?')) api('POST', '/api/claude/admin', { action: 'delete-kb', payload: { id: t.dataset.delKb } }).then(function (s) { snap = s; renderAdmin(); }).catch(function (er) { alert(er.message); }); }
    if (t.dataset.delEdge) { api('POST', '/api/claude/admin', { action: 'delete-edge', payload: { id: Number(t.dataset.delEdge) } }).then(function (s) { snap = s; renderAdmin(); loadMap(); }).catch(function (er) { alert(er.message); }); }
    if (t.dataset.delRef) { var s = document.querySelector('#kbForm textarea'); s.value = t.dataset.delRef; }
  });
  document.addEventListener('change', function (e) {
    var t = e.target;
    if (t && t.dataset && t.dataset.proc) api('POST', '/api/claude/admin', { action: 'set-procedure', payload: { id: t.dataset.proc, approved: t.checked } }).then(function (s) { snap = s; renderAdmin(); }).catch(function (er) { alert(er.message); t.checked = !t.checked; });
  });
  var seedBtn = $('#seedBtn'); if (seedBtn) seedBtn.addEventListener('click', function () { api('POST', '/api/claude/admin', { action: 'seed-demo' }).then(function (s) { snap = s; renderAdmin(); }).catch(function (er) { alert(er.message); }); });
  $('#kbForm').addEventListener('submit', function (e) {
    e.preventDefault();
    api('POST', '/api/claude/admin', { action: 'add-kb', payload: { title: $('#kt').value, content: $('#kc').value, keywords: $('#kk').value, audience: $('#ka').value, sourceLabel: $('#ks').value, sourceHref: $('#kh').value } })
      .then(function (s) { snap = s; e.target.reset(); renderAdmin(); }).catch(function (er) { alert(er.message); });
  });

  // ---------------- map
  var mapData = null;
  function loadMap() {
    api('GET', '/api/claude/map').then(function (m) { mapData = m; drawMap(); $('#mapNote').textContent = m.note || ''; }).catch(function (e) { $('#mapNote').textContent = e.message; });
  }
  function drawMap() {
    var svg = $('#iso'); while (svg.firstChild) svg.removeChild(svg.firstChild);
    if (!mapData) return;
    var nodes = mapData.nodes, edges = mapData.edges, cx = 450, cy = 330, R = 210;
    var pos = {};
    nodes.forEach(function (n, i) {
      if (n.kind === 'public') { pos[n.id] = { x: -R * 0.72 + (i === 0 ? -40 : 70), y: -60 + i * 70 }; return; }
      var a = (i / nodes.filter(function (x) { return x.kind !== 'public'; }).length) * Math.PI * 2;
      pos[n.id] = { x: Math.cos(a) * R, y: Math.sin(a) * R * 0.62 };
    });
    var yaw = (Number($('#yaw').value) || 0) * Math.PI / 180, cs = Math.cos(yaw), sn = Math.sin(yaw);
    function proj(p, z) { var x = p.x * cs - p.y * sn, y = p.x * sn + p.y * cs; return { x: cx + x, y: cy + y * 0.55 - (z || 0) }; }
    function el(tag, attrs, parent) { var e = document.createElementNS(NS, tag); Object.keys(attrs).forEach(function (k) { e.setAttribute(k, attrs[k]); }); (parent || svg).appendChild(e); return e; }
    edges.forEach(function (e) {
      var a = pos[e.from], b = pos[e.to]; if (!a || !b) return;
      var p1 = proj(a, 0), p2 = proj(b, 0);
      el('line', { x1: p1.x, y1: p1.y, x2: p2.x, y2: p2.y, stroke: e.sample ? '#d08a00' : '#006c65', 'stroke-width': e.wheelchair ? 4 : 3, 'stroke-dasharray': e.sample ? '7 6' : '', 'stroke-linecap': 'round' });
      var mid = proj({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }, 0);
      el('text', { x: mid.x, y: mid.y - 4, 'text-anchor': 'middle', fill: '#48625f' }).textContent = e.meters + 'm' + (e.wheelchair ? ' ♿' : '');
    });
    nodes.forEach(function (n) {
      var p = pos[n.id], h = n.kind === 'department' ? 34 : 14;
      var base = proj(p, 0), top = proj(p, h);
      var g = el('g', { class: 'node' });
      el('polygon', { points: [top.x, top.y - 9, top.x + 17, top.y, top.x, top.y + 9, top.x - 17, top.y].map(function (v) { return v.toFixed(1); }).join(' '), fill: n.kind === 'department' ? '#00897e' : '#4f7c78', stroke: '#fff', 'stroke-width': 1 }, g);
      el('line', { x1: top.x - 17, y1: top.y, x2: top.x - 17, y2: base.y, stroke: '#00645e', 'stroke-width': 2 }, g);
      el('line', { x1: top.x + 17, y1: top.y, x2: top.x + 17, y2: base.y, stroke: '#00645e', 'stroke-width': 2 }, g);
      el('line', { x1: top.x, y1: top.y + 9, x2: top.x, y2: base.y + 9, stroke: '#00645e', 'stroke-width': 2 }, g);
      var t = el('text', { x: top.x, y: top.y - 13, 'text-anchor': 'middle', 'font-weight': n.kind === 'department' ? 600 : 400 }, g);
      t.textContent = n.label.length > 22 ? n.label.slice(0, 21) + '…' : n.label;
      g.addEventListener('click', function () { $('#to').value = n.id; });
    });
  }
  $('#yaw').addEventListener('input', drawMap);
  $('#routeBtn').addEventListener('click', function () {
    api('POST', '/api/claude/route', { from: $('#from').value, to: $('#to').value, wheelchair: $('#wc').checked }).then(function (r) {
      if (!r.ok) { $('#steps').innerHTML = '<li>' + esc(r.reason === 'same' ? 'Bạn đã ở điểm đến.' : r.reason === 'unknown_location' ? 'Điểm đi/đến không có trong sơ đồ.' : 'Chưa có tuyến đã duyệt giữa hai điểm này (hoặc không dùng được xe lăn).') + '</li>'; return; }
      $('#steps').innerHTML = r.steps.map(function (s) { return '<li>' + esc(s.instruction) + ' <span class="muted">(' + s.meters + 'm' + (s.sample ? ' · tuyến mẫu' : '') + ')</span></li>'; }).join('') + '<li><b>Tổng: ' + r.distance + ' m</b></li>';
    }).catch(function (e) { $('#steps').innerHTML = '<li>' + esc(e.message) + '</li>'; });
  });
  $('#addEdge').addEventListener('click', function () {
    api('POST', '/api/claude/admin', { action: 'add-edge', payload: { from: $('#nf').value, to: $('#nt').value, meters: Number($('#nm').value), wheelchair: $('#nwc').checked, instruction: $('#ni').value } })
      .then(function (s) { snap = s; renderAdmin(); loadMap(); $('#ni').value = ''; }).catch(function (e) { alert(e.message); });
  });

  // ---------------- adapters
  function loadAdapters() {
    api('GET', '/api/claude/integrations').then(function (r) {
      $('#adapters').innerHTML = r.adapters.map(function (a) {
        return '<div class="item"><div><b>' + esc(a.label) + '</b> <span class="tag' + (a.configured ? '' : ' warn') + '">' + (a.configured ? 'đã cấu hình' : 'chưa cấu hình') + '</span><div class="muted">' + esc(a.envVar) + ' — ' + esc(a.note) + '</div></div></div>';
      }).join('');
    }).catch(function (e) { $('#adapters').textContent = e.message; });
  }
  $('#ocrPick').addEventListener('click', function () { $('#ocrFile').click(); });
  $('#ocrFile').addEventListener('change', function () {
    var f = $('#ocrFile').files[0]; if (!f) return;
    if (f.size > 3 * 1024 * 1024) { $('#ocrOut').textContent = 'Ảnh quá lớn (tối đa ~3MB sau mã hoá base64).'; return; }
    var fr = new FileReader();
    fr.onload = function () {
      var b64 = String(fr.result).split(',')[1];
      $('#ocrOut').textContent = 'Đang gửi tới OCR...';
      api('POST', '/api/claude/ocr', { imageBase64: b64, mimeType: f.type }).then(function (r) {
        $('#ocrOut').textContent = (r.text || '') + '\n' + JSON.stringify(r.fields || {}, null, 2) + '\n' + (r.warning || '');
      }).catch(function (e) { $('#ocrOut').textContent = e.message; });
    };
    fr.readAsDataURL(f);
  });
  $('#extBtn').addEventListener('click', function () {
    api('POST', '/api/claude/integrations', { system: $('#sys').value, query: $('#extQ').value }).then(function (r) { $('#ocrOut').textContent = JSON.stringify(r, null, 2); }).catch(function (e) { $('#ocrOut').textContent = e.message; });
  });

  // ---------------- auto-confirm
  $('#evalBtn').addEventListener('click', function () {
    var list; try { list = JSON.parse($('#cands').value); } catch (e) { $('#autoOut').textContent = 'JSON không hợp lệ.'; return; }
    api('POST', '/api/claude/auto-confirm/evaluate', { candidates: list }).then(function (r) {
      $('#autoOut').textContent = JSON.stringify(r, null, 2);
      $('#autoOut').dataset.codes = JSON.stringify(r.autoConfirmCodes || []);
    }).catch(function (e) { $('#autoOut').textContent = e.message; });
  });
  $('#confirmBtn').addEventListener('click', function () {
    var codes = []; try { codes = JSON.parse($('#autoOut').dataset.codes || '[]'); } catch (e) {}
    if (!codes.length) { $('#autoOut').textContent = 'Hãy bấm Đánh giá trước để có mã đủ điều kiện.'; return; }
    api('POST', '/api/claude/auto-confirm/confirm', { codes: codes }).then(function (r) { $('#autoOut').textContent = JSON.stringify(r, null, 2); }).catch(function (e) { $('#autoOut').textContent = e.message; });
  });

  // ---------------- verify
  function loadVerify() {
    api('GET', '/api/claude/verify/status').then(function (v) {
      $('#verifyStatus').innerHTML = [
        ['Gemini decision', v.gemini.configured ? 'đã cấu hình · ' + v.gemini.model : 'chưa cấu hình (GEMINI_API_KEY)'],
        ['Rattle', 'bật · kiểm tra tất định mỗi câu trả lời'],
        ['Lean 4', v.lean.fileExists ? (v.lean.configured ? 'đã có lean · ' + v.lean.binary : 'có ' + v.lean.file + ' · chưa cài lean') : 'thiếu tệp Lean']
      ].map(function (x) { return '<div class="card"><b>' + esc(x[1]) + '</b>' + esc(x[0]) + '</div>'; }).join('');
    }).catch(function (e) { $('#verifyStatus').textContent = e.message; });
  }
  var suiteBtn = $('#runSuite'); if (suiteBtn) suiteBtn.addEventListener('click', function () {
    $('#suiteOut').textContent = 'Đang chạy...';
    api('GET', '/api/claude/verify/suite').then(function (s) {
      var rows = s.rattle.map(function (r) { return '<div class="item"><div><b>' + esc(r.q) + '</b> <span class="muted">' + esc(r.mode) + ' · ' + esc(r.handledBy) + ' → ' + esc(r.intent) + '</span></div><span class="tag' + (r.ok ? '' : ' warn') + '">' + (r.ok ? 'đạt' : 'lỗi') + '</span></div>'; }).join('');
      rows += s.autoConfirm.map(function (r) { return '<div class="item"><div>Tự xác nhận ca ' + r.case + ': mong ' + esc(r.want) + ' · nhận ' + esc(r.got) + '</div><span class="tag' + (r.ok ? '' : ' warn') + '">' + (r.ok ? 'đạt' : 'lỗi') + '</span></div>'; }).join('');
      rows += s.guard.map(function (r) { return '<div class="item"><div>Bộ lọc: ' + esc(r.input) + '</div><span class="tag' + (r.ok ? '' : ' warn') + '">' + (r.ok ? 'đạt' : 'lỗi') + '</span></div>'; }).join('');
      $('#suiteOut').innerHTML = '<p><b>' + s.passed + '/' + s.total + ' đạt</b> <span class="muted">(' + esc(s.generatedAt) + ')</span></p>' + rows;
    }).catch(function (e) { $('#suiteOut').textContent = e.message; });
  });
  var leanBtn = $('#runLean'); if (leanBtn) leanBtn.addEventListener('click', function () {
    api('POST', '/api/claude/verify/lean', {}).then(function (r) {
      $('#suiteOut').textContent = r.ran ? (r.ok ? 'Lean 4: đạt — ' : 'Lean 4: lỗi — ') + r.detail : 'Lean 4: ' + r.detail;
    }).catch(function (e) { $('#suiteOut').textContent = e.message; });
  });
  var rattleBtn = $('#runRattle'); if (rattleBtn) rattleBtn.addEventListener('click', function () {
    if (!$('#rq').value.trim()) return;
    api('POST', '/api/claude/verify/rattle', { q: $('#rq').value, mode: $('#rmode').value }).then(function (r) {
      $('#rattleOut').textContent = 'Kết luận: ' + (r.rattle.verdict === 'pass' ? 'ĐẠT' : 'LỖI') + ' (' + r.rattle.failures + ' lỗi)\n' + r.rattle.checks.map(function (c) { return (c.ok ? '✓ ' : '✗ ') + c.name + (c.detail ? ' — ' + c.detail : ''); }).join('\n') + '\n\n' + r.answer.title + '\n' + r.answer.text;
    }).catch(function (e) { $('#rattleOut').textContent = e.message; });
  });

  push('bot', 'Bình Tân AI · Bổ sung của Claude', 'Nhập câu hỏi về thủ tục, vị trí, khoa, giấy tờ. Khi bộ não cục bộ chưa trả lời được, trang này tìm trong kho tri thức đã duyệt (RAG hashing cục bộ). Không nhập số điện thoại, giấy tờ. Gặp dấu hiệu cấp cứu hãy gọi 115 hoặc đến khoa Cấp cứu.');
  refreshSession().catch(function () {});
})();
