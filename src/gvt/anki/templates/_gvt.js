/* Greek Verb Trainer — логика карточек (ES2017, без зависимостей).
 * Подключается загрузчиком из шаблона: _persistence.js → _rules.js → _gvt.js,
 * затем вызывается GVT.render(rootElement).
 */
(function () {
  'use strict';

  var G = { version: '__GVT_VERSION__' };

  // ------------------------------------------------------------------ текст

  function nfc(s) { return String(s == null ? '' : s).normalize('NFC'); }
  function stripAll(s) { return nfc(s).normalize('NFD').replace(/[́̈]/g, '').normalize('NFC'); }

  function normalize(s) {
    s = nfc(s).trim().toLowerCase();
    s = s.replace(/[‐-―−]/g, '-').replace(/\s+/g, ' ');
    // конечная сигма
    s = s.replace(/σ(?=$|[^Ͱ-Ͽἀ-῿])/g, 'ς');
    // латинские двойники, которые часто прилетают с клавиатуры
    s = s.replace(/[;΄]/g, '');
    return s;
  }

  function escapeHtml(s) {
    return nfc(s).replace(/[&<>"']/g, function (c) {
      return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c];
    });
  }

  // посимвольный дифф (LCS) → [[op, ch]], op ∈ '=', '-', '+'
  function diff(a, b) {
    a = Array.from(a); b = Array.from(b);
    var n = a.length, m = b.length, i, j;
    var dp = [];
    for (i = 0; i <= n; i++) { dp.push(new Array(m + 1).fill(0)); }
    for (i = n - 1; i >= 0; i--) {
      for (j = m - 1; j >= 0; j--) {
        dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
      }
    }
    var out = []; i = 0; j = 0;
    while (i < n && j < m) {
      if (a[i] === b[j]) { out.push(['=', a[i]]); i++; j++; }
      else if (dp[i + 1][j] >= dp[i][j + 1]) { out.push(['-', a[i]]); i++; }
      else { out.push(['+', b[j]]); j++; }
    }
    while (i < n) { out.push(['-', a[i++]]); }
    while (j < m) { out.push(['+', b[j++]]); }
    return out;
  }

  function diffHtml(input, correct) {
    // что ввёл пользователь: лишнее зачёркнуто; чего не хватает — подчёркнуто
    return diff(input, correct).map(function (d) {
      var c = escapeHtml(d[1]);
      if (d[0] === '=') { return c; }
      if (d[0] === '-') { return '<del>' + c + '</del>'; }
      return '<ins>' + c + '</ins>';
    }).join('');
  }

  function markStress(word) {
    // подсветить ударную гласную
    return escapeHtml(word).replace(/([άέήίόύώΐΰ])/g, '<span class="stress">$1</span>');
  }

  /* Сравнение ответа (§7.2). Возвращает {status: ok|stress|wrong|empty, match}. */
  function check(input, correct, accept, stripPrefix) {
    var n = normalize(input);
    if (stripPrefix) { n = n.replace(new RegExp('^' + stripPrefix + '\\s+'), ''); }
    if (!n) { return { status: 'empty', match: correct }; }
    var all = [correct].concat(accept || []);
    var i;
    for (i = 0; i < all.length; i++) {
      if (normalize(all[i]) === n) { return { status: 'ok', match: all[i] }; }
    }
    for (i = 0; i < all.length; i++) {
      if (stripAll(normalize(all[i])) === stripAll(n)) { return { status: 'stress', match: all[i] }; }
    }
    return { status: 'wrong', match: correct, input: n };
  }

  G.normalize = normalize; G.check = check; G.diff = diff; G.stripAll = stripAll;

  // ------------------------------------------------------------------ состояние front → back

  function store() {
    if (window.Persistence && window.Persistence.isAvailable()) { return window.Persistence; }
    // запасной вариант: глобальный объект (живёт, пока вебвью не перезагружен)
    window.__gvtState = window.__gvtState || {};
    return {
      setItem: function (k, v) { window.__gvtState[k] = v; },
      getItem: function (k) { return k in window.__gvtState ? window.__gvtState[k] : null; },
      clear: function () { window.__gvtState = {}; }
    };
  }

  function rnd(n) { return Math.floor(Math.random() * n); }
  function shuffle(a) {
    a = a.slice();
    for (var i = a.length - 1; i > 0; i--) { var j = rnd(i + 1); var t = a[i]; a[i] = a[j]; a[j] = t; }
    return a;
  }

  /* 3 дистрактора. d = [[form, category, of?], ...]; у stress `of` — форма, двойником которой он является.
     Ударный двойник верного ответа один не показывается: иначе верный — «один из двух почти одинаковых».
     Поэтому либо (≈1/3 или если содержательных мало) режим 2×2: двойник верного + дистрактор X + двойник X,
     либо только содержательные дистракторы из разных категорий. */
  function pickDistractors(d, n, correct) {
    n = n || 3;
    var plain = d.filter(function (x) { return x[1] !== 'stress'; });
    var stress = d.filter(function (x) { return x[1] === 'stress'; });
    var twinsOf = function (f) { return stress.filter(function (x) { return x[2] === f; }); };
    var pairs = plain.filter(function (x) { return twinsOf(x[0]).length; });
    var ownTwins = correct ? twinsOf(correct) : [];
    if (n === 3 && ownTwins.length && pairs.length && (plain.length < n || rnd(3) === 0)) {
      var x = pairs[rnd(pairs.length)], tx = twinsOf(x[0]);
      return [ownTwins[rnd(ownTwins.length)], x, tx[rnd(tx.length)]];
    }
    var byCat = {};
    plain.forEach(function (x) { (byCat[x[1]] = byCat[x[1]] || []).push(x); });
    var cats = shuffle(Object.keys(byCat));
    var picked = [], used = {};
    cats.forEach(function (c) {
      if (picked.length < n) {
        var x = byCat[c][rnd(byCat[c].length)];
        picked.push(x); used[x[0]] = true;
      }
    });
    shuffle(plain).concat(shuffle(stress)).forEach(function (x) {
      if (picked.length < n && !used[x[0]]) { picked.push(x); used[x[0]] = true; }
    });
    return picked;
  }
  G.pickDistractors = pickDistractors;

  // ------------------------------------------------------------------ данные заметки

  function readData(root) {
    var box = root.querySelector('.gvt-data') || document.querySelector('.gvt-data');
    var data = {};
    if (!box) { return data; }
    Array.prototype.forEach.call(box.children, function (el) {
      var k = el.getAttribute('data-f');
      var t = el.textContent;
      if (/JSON$/.test(k) || k === 'Examples') {
        try { data[k] = t.trim() ? JSON.parse(t) : {}; } catch (e) { data[k] = {}; data._errors = (data._errors || []).concat(k); }
      } else {
        data[k] = nfc(t).trim();
      }
    });
    return data;
  }

  var PERSONS = ['1s', '2s', '3s', '1p', '2p', '3p'];
  var PRONOUNS = { '1s': 'εγώ', '2s': 'εσύ', '3s': 'αυτός', '1p': 'εμείς', '2p': 'εσείς', '3p': 'αυτοί' };
  var TENSES = [
    ['pres', 'Ενεστώτας'], ['imperf', 'Παρατατικός'], ['aor', 'Αόριστος'],
    ['fut_simple', 'Απλός Μέλλοντας'], ['fut_cont', 'Εξακολουθητικός Μέλλοντας'],
    ['perf', 'Παρακείμενος'], ['pluperf', 'Υπερσυντέλικος'], ['fut_perf', 'Συντελεσμένος Μέλλοντας']
  ];
  var TENSE_NAME = {}; TENSES.forEach(function (t) { TENSE_NAME[t[0]] = t[1]; });
  var TENSE_RU = {
    pres: 'настоящее', imperf: 'прошедшее длительное (несов. вид)',
    aor: 'прошедшее однократное (сов. вид)', fut_simple: 'будущее однократное (сов. вид)',
    fut_cont: 'будущее длительное (несов. вид)', perf: 'перфект: «уже сделал(а)»',
    pluperf: 'плюсквамперфект: «сделал(а) ещё до того»',
    fut_perf: 'будущее завершённое: «к тому моменту уже сделаю»',
    imperative: 'повелительное наклонение (сов. вид)', subj: 'να / ας + форма (υποτακτική)',
    infinitive: 'неизменяемая форма для Παρακείμενου / Υπερσυντέλικου'
  };
  TENSE_NAME.imperative = 'Προστακτική'; TENSE_NAME.imp = 'Προστακτική'; TENSE_NAME.subj = 'Υποτακτική';
  PRONOUNS.sg = 'εσύ'; PRONOUNS.pl = 'εσείς';

  var SLOTS = {
    future: { title: 'Απλός Μέλλοντας', ru: TENSE_RU.fut_simple, prefix: 'θα', field: 'Future', table: 'fut_simple', rule: 'fut_simple', ex: ['fut_simple', 'subj'] },
    aorist: { title: 'Αόριστος', ru: TENSE_RU.aor, prefix: '', field: 'Aorist', table: 'aor', rule: 'aor', ex: ['aor'] },
    imperfect: { title: 'Παρατατικός', ru: TENSE_RU.imperf, prefix: '', field: 'Imperfect', table: 'imperf', rule: 'imperf', ex: ['imperf'] },
    imperative: { title: 'Προστακτική', ru: TENSE_RU.imperative, prefix: '', field: null, table: null, rule: 'imperative', ex: ['imp'] },
    infinitive: { title: 'Απαρέμφατο', ru: TENSE_RU.infinitive, prefix: 'έχω', field: 'Infinitive', table: 'perf', rule: 'infinitive', ex: ['perf', 'pluperf'] }
  };
  // уровень 3: «слот» = время
  var PERSON_SLOTS = {
    pres: { title: TENSE_NAME.pres, ru: TENSE_RU.pres, prefix: '', table: 'pres', rule: 'pres', ex: ['pres'] },
    imperf: { title: TENSE_NAME.imperf, ru: TENSE_RU.imperf, prefix: '', table: 'imperf', rule: 'imperf', ex: ['imperf'] },
    aor: { title: TENSE_NAME.aor, ru: TENSE_RU.aor, prefix: '', table: 'aor', rule: 'aor', ex: ['aor'] },
    fut_simple: { title: TENSE_NAME.fut_simple, ru: TENSE_RU.fut_simple, prefix: 'θα', table: 'fut_simple', rule: 'fut_simple', ex: ['fut_simple', 'subj'] }
  };

  /* Правильный ответ слота principal.* (для повелительного — «sg - pl»). */
  function principalAnswer(data, slot) {
    if (slot === 'imperative') {
      return (data.ImperativeSg || '—') + ' - ' + (data.ImperativePl || '—');
    }
    return data[SLOTS[slot].field];
  }

  // ------------------------------------------------------------------ рендер: общие блоки

  function el(tag, cls, html) {
    var e = document.createElement(tag);
    if (cls) { e.className = cls; }
    if (html != null) { e.innerHTML = html; }
    return e;
  }

  function header(data, slot, def) {
    var s = def || SLOTS[slot];
    var h = el('div', 'gvt-head');
    h.appendChild(el('div', 'gvt-lemma', escapeHtml(data.Lemma)));
    var q = s.title;
    if (slot === 'imperative') { q += ' <span class="gvt-sub">(εσύ – εσείς)</span>'; }
    if (s.prefix) { q += ' <span class="gvt-sub">(' + s.prefix + ' …)</span>'; }
    h.appendChild(el('div', 'gvt-q', '→ ' + q + '?'));
    if (s.ru) { h.appendChild(el('div', 'gvt-ru', escapeHtml(s.ru))); }
    return h;
  }

  function hint(data) {
    if (!data.Translation) { return el('div'); }
    var d = el('details', 'gvt-hint');
    d.appendChild(el('summary', null, 'перевод'));
    d.appendChild(el('div', null, escapeHtml(data.Translation)));
    return d;
  }

  function breakdownHtml(parts, fallback) {
    if (!parts || !parts.length) { return escapeHtml(fallback); }
    return parts.map(function (p) {
      return '<span class="bd-' + p[1] + '">' + escapeHtml(p[0]) + '</span>';
    }).join('<span class="bd-dot">·</span>');
  }

  function auxHtml(form) {
    // θα / έχω / είχα — вспомогательная часть серым
    var w = nfc(form).split(' ');
    if (w.length === 1) { return escapeHtml(form); }
    var last = w.pop();
    return '<span class="aux">' + escapeHtml(w.join(' ')) + '</span> ' + escapeHtml(last);
  }

  function tenseTable(par, tense, target, prefix) {
    var t = par[tense];
    if (!t) { return null; }
    var tb = el('table', 'gvt-table');
    PERSONS.forEach(function (p) {
      if (!t[p]) { return; }
      var tr = el('tr', p === target ? 'target' : null);
      tr.appendChild(el('td', 'pron', PRONOUNS[p]));
      var form = (prefix ? prefix + ' ' : '') + t[p];
      tr.appendChild(el('td', null, auxHtml(form)));
      tb.appendChild(tr);
    });
    return tb;
  }

  function imperativeTable(data) {
    var tb = el('table', 'gvt-table');
    [['εσύ', data.ImperativeSg], ['εσείς', data.ImperativePl]].forEach(function (r) {
      var tr = el('tr', 'target');
      tr.appendChild(el('td', 'pron', r[0]));
      tr.appendChild(el('td', null, escapeHtml(r[1] || '—')));
      tb.appendChild(tr);
    });
    return tb;
  }

  function ruleBlock(id, depth) {
    var R = window.GVT_RULES || {};
    var r = R[id];
    var box = el('div', 'gvt-rule');
    if (!r) { box.innerHTML = '<em>нет правила ' + escapeHtml(id) + '</em>'; return box; }
    box.appendChild(el('div', 'gvt-rule-title', escapeHtml(r.title)));
    box.appendChild(el('div', 'gvt-rule-body', r.html));
    if (r.see_also && r.see_also.length && depth < 4) {
      var see = el('div', 'gvt-see', 'см. также: ');
      var slot = el('div', 'gvt-see-slot');
      r.see_also.forEach(function (sid) {
        if (!R[sid]) { return; }
        var b = el('button', 'gvt-link', escapeHtml(R[sid].title));
        b.type = 'button';
        b.addEventListener('click', function (ev) {
          ev.preventDefault(); ev.stopPropagation();
          var open = slot.querySelector('[data-rule="' + sid + '"]');
          if (open) { open.remove(); b.classList.remove('on'); return; }
          var inner = ruleBlock(sid, depth + 1);
          inner.setAttribute('data-rule', sid);
          slot.appendChild(inner); b.classList.add('on');
        });
        see.appendChild(b);
      });
      box.appendChild(see);
      box.appendChild(slot);
    }
    return box;
  }

  function whyBlock(data, slot, def) {
    def = def || SLOTS[slot];
    var meta = data.MetaJSON || {};
    var ids = (meta.rules || []).slice();
    var sr = def.rule;
    if (ids.indexOf(sr) < 0) { ids.push(sr); }
    var d = el('details', 'gvt-why');
    d.appendChild(el('summary', null, 'Почему так'));
    if (data.AugmentHint && (slot === 'aorist' || slot === 'imperfect')) {
      d.appendChild(el('div', 'gvt-note', escapeHtml(data.AugmentHint)));
    }
    ids.forEach(function (id) { d.appendChild(ruleBlock(id, 0)); });
    return d;
  }

  function paradigmBlock(data, activeTense) {
    var par = data.ParadigmJSON || {};
    var d = el('details', 'gvt-par');
    d.appendChild(el('summary', null, 'Вся парадигма'));
    var tabs = el('div', 'gvt-tabs');
    var body = el('div', 'gvt-tab-body');
    var list = TENSES.filter(function (t) { return par[t[0]]; });
    if (data.ImperativeSg || data.ImperativePl) { list.push(['imperative', 'Προστακτική']); }
    function show(key) {
      body.innerHTML = '';
      Array.prototype.forEach.call(tabs.children, function (b) {
        b.classList.toggle('on', b.getAttribute('data-t') === key);
      });
      if (TENSE_RU[key]) { body.appendChild(el('div', 'gvt-cap', escapeHtml(TENSE_NAME[key] + ' · ' + TENSE_RU[key]))); }
      if (key === 'imperative') { body.appendChild(imperativeTable(data)); return; }
      var prefix = key === 'fut_simple' ? 'θα' : '';
      body.appendChild(tenseTable(par, key, null, prefix));
    }
    list.forEach(function (t) {
      var b = el('button', 'gvt-tab', escapeHtml(t[1]));
      b.type = 'button';
      b.setAttribute('data-t', t[0]);
      b.addEventListener('click', function (ev) { ev.preventDefault(); ev.stopPropagation(); show(t[0]); });
      tabs.appendChild(b);
    });
    d.appendChild(tabs); d.appendChild(body);
    show(activeTense && par[activeTense] ? activeTense : 'pres');
    return d;
  }

  // ------------------------------------------------------------------ переворот карточки

  function flip() {
    if (G.noAutoFlip) { return; }
    try {
      if (typeof window.pycmd === 'function') { window.pycmd('ans'); return; }
      if (typeof window.showAnswer === 'function') { window.showAnswer(); return; }
      if (/Android/.test(navigator.userAgent)) { window.location.href = 'signal:show_answer'; }
    } catch (e) { /* ручной переворот */ }
  }

  // ------------------------------------------------------------------ лицевая сторона

  function stateKey(data, slot, mode) { return [data.Lemma, slot, mode].join('|'); }

  function frontMcq(root, data, slot) {
    var correct = principalAnswer(data, slot);
    var dist = (data.DistractorsJSON || {})['principal.' + slot] || [];
    var picked = pickDistractors(dist, 3, correct);
    var options = shuffle([[correct, 'correct']].concat(picked));
    var st = store();
    st.clear();
    var state = { key: stateKey(data, slot, 'mcq'), options: options, choice: null };
    st.setItem('gvt', state);

    var box = el('div', 'gvt-options');
    var prefix = SLOTS[slot].prefix;
    options.forEach(function (o, i) {
      var b = el('button', 'gvt-opt', (prefix ? '<span class="aux">' + prefix + '</span> ' : '') + escapeHtml(o[0]));
      b.type = 'button';
      b.addEventListener('click', function (ev) {
        ev.preventDefault(); ev.stopPropagation();
        state.choice = i;
        st.setItem('gvt', state);
        Array.prototype.forEach.call(box.children, function (x) { x.classList.remove('chosen'); });
        b.classList.add('chosen');
        setTimeout(flip, 120);
      });
      box.appendChild(b);
    });
    root.appendChild(box);
  }

  function frontType(root, data, slot) {
    var st = store();
    st.clear();
    var state = { key: stateKey(data, slot, 'type'), inputs: [] };
    st.setItem('gvt', state);
    var parts = slot === 'imperative'
      ? [['εσύ', data.ImperativeSg], ['εσείς', data.ImperativePl]].filter(function (p) { return p[1]; })
      : [[SLOTS[slot].prefix, data[SLOTS[slot].field]]];
    var form = el('form', 'gvt-type');
    form.setAttribute('autocomplete', 'off');
    var inputs = [];
    parts.forEach(function (p, i) {
      var row = el('label', 'gvt-inrow');
      if (p[0]) { row.appendChild(el('span', 'aux', escapeHtml(p[0]))); }
      var inp = document.createElement('input');
      inp.type = 'text'; inp.lang = 'el';
      ['autocapitalize', 'autocorrect'].forEach(function (a) { inp.setAttribute(a, 'off'); });
      inp.setAttribute('autocomplete', 'off'); inp.setAttribute('spellcheck', 'false');
      inp.className = 'gvt-input';
      inp.addEventListener('input', function () {
        state.inputs[i] = inp.value; st.setItem('gvt', state);
      });
      row.appendChild(inp); form.appendChild(row); inputs.push(inp);
    });
    var go = el('button', 'gvt-go', 'Проверить');
    go.type = 'submit';
    form.appendChild(go);
    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      state.inputs = inputs.map(function (x) { return x.value; });
      st.setItem('gvt', state);
      flip();
    });
    root.appendChild(form);
    setTimeout(function () { if (inputs[0]) { inputs[0].focus(); } }, 50);
  }

  // ------------------------------------------------------------------ оборотная сторона

  function resultMcq(data, slot, state) {
    var box = el('div', 'gvt-result');
    if (!state || state.key !== stateKey(data, slot, 'mcq') || state.choice == null) {
      box.appendChild(el('div', 'gvt-status none', 'вариант не выбран'));
      return box;
    }
    var chosen = state.options[state.choice];
    var ok = chosen[1] === 'correct';
    box.appendChild(el('div', 'gvt-status ' + (ok ? 'ok' : 'wrong'), ok ? '✅ верно' : '❌ неверно'));
    var list = el('div', 'gvt-options done');
    state.options.forEach(function (o, i) {
      var cls = 'gvt-opt';
      if (o[1] === 'correct') { cls += ' right'; }
      if (i === state.choice && o[1] !== 'correct') { cls += ' chosen-wrong'; }
      var tag = o[1] !== 'correct' ? ' <span class="cat">' + escapeHtml(o[1]) + '</span>' : '';
      list.appendChild(el('div', cls, escapeHtml(o[0]) + tag));
    });
    box.appendChild(list);
    return box;
  }

  function resultType(data, slot, state) {
    var box = el('div', 'gvt-result');
    var acc = (data.AcceptJSON || {})['principal.' + slot] || [];
    if (!state || state.key !== stateKey(data, slot, 'type')) {
      box.appendChild(el('div', 'gvt-status none', 'ответ не введён'));
      return box;
    }
    var parts;
    if (slot === 'imperative') {
      var accSg = [], accPl = [];
      acc.forEach(function (a) { var x = a.split(' - '); accSg.push(x[0]); accPl.push(x[1]); });
      parts = [];
      if (data.ImperativeSg) { parts.push([data.ImperativeSg, accSg]); }
      if (data.ImperativePl) { parts.push([data.ImperativePl, accPl]); }
    } else {
      parts = [[data[SLOTS[slot].field], acc]];
    }
    var worst = 'ok';
    var rank = { ok: 0, stress: 1, wrong: 2, empty: 2 };
    parts.forEach(function (p, i) {
      var input = (state.inputs || [])[i] || '';
      var r = check(input, p[0], p[1], SLOTS[slot].prefix);
      if (rank[r.status] > rank[worst]) { worst = r.status; }
      var row = el('div', 'gvt-typed ' + r.status);
      if (r.status === 'ok') {
        row.innerHTML = '✅ ' + escapeHtml(input) + (r.match !== p[0] ? ' <span class="gvt-sub">(вариант; основной: ' + escapeHtml(p[0]) + ')</span>' : '');
      } else if (r.status === 'stress') {
        row.innerHTML = '⚠️ форма верна, ударение нет: ' + escapeHtml(input) + ' → ' + markStress(r.match);
      } else if (r.status === 'empty') {
        row.innerHTML = '❌ пусто';
      } else {
        row.innerHTML = '❌ <span class="gvt-diff">' + diffHtml(r.input, p[0]) + '</span> → <b>' + escapeHtml(p[0]) + '</b>';
      }
      box.appendChild(row);
    });
    box.insertBefore(el('div', 'gvt-status ' + (worst === 'empty' ? 'wrong' : worst),
      { ok: '✅ верно', stress: '⚠️ ударение', wrong: '❌ неверно', empty: '❌ нет ответа' }[worst]), box.firstChild);
    return box;
  }

  function back(root, data, slot, mode) {
    var state = store().getItem('gvt');
    var meta = data.MetaJSON || {};
    var ans = el('div', 'gvt-answer');
    var prefix = SLOTS[slot].prefix;
    if (slot === 'imperative') {
      ans.innerHTML = escapeHtml(principalAnswer(data, slot)).replace(' - ', ' <span class="aux">–</span> ');
    } else {
      ans.innerHTML = (prefix ? '<span class="aux">' + prefix + '</span> ' : '') +
        breakdownHtml((meta.breakdown || {})[slot], principalAnswer(data, slot));
    }
    root.appendChild(ans);
    root.appendChild(mode === 'mcq' ? resultMcq(data, slot, state) : resultType(data, slot, state));
    var s = SLOTS[slot];
    var tbl = slot === 'imperative' ? imperativeTable(data)
      : tenseTable(data.ParadigmJSON || {}, s.table, '1s', slot === 'future' ? 'θα' : '');
    if (tbl) {
      var tk = slot === 'imperative' ? 'imperative' : s.table;
      var cap = el('div', 'gvt-cap', escapeHtml((TENSE_NAME[tk] || s.title) + ' · ' + (TENSE_RU[tk] || '')));
      root.appendChild(cap); root.appendChild(tbl);
    }
    if (data.Translation) { root.appendChild(el('div', 'gvt-tr', escapeHtml(data.Translation))); }
    root.appendChild(whyBlock(data, slot));
    root.appendChild(paradigmBlock(data, s.table || 'aor'));
    root.appendChild(examplesBlock(data, s.ex, null));
    if (meta.review_notes && meta.review_notes.length) {
      var n = el('details', 'gvt-review');
      n.appendChild(el('summary', null, 'заметки сверки со словарями'));
      n.appendChild(el('div', null, meta.review_notes.map(escapeHtml).join('<br>')));
      root.appendChild(n);
    }
  }

  // ------------------------------------------------------------------ примеры (Tatoeba)

  /* prefer: список префиксов слотов ('aor', 'fut_simple'…); exact: точный слот 'aor.1p' */
  function examplesBlock(data, prefer, exact) {
    var list = Array.isArray(data.Examples) ? data.Examples : [];
    if (!list.length) { return el('div'); }
    function score(e) {
      var best = 0;
      e.hits.forEach(function (h) {
        if (exact && h[1] === exact) { best = Math.max(best, 3); }
        else if (prefer.indexOf(h[1].split('.')[0]) >= 0) { best = Math.max(best, 2); }
        else { best = Math.max(best, 1); }
      });
      return best;
    }
    var ranked = list.map(function (e, i) { return [score(e), e.lang === 'ru' ? 1 : 0, -i, e]; })
      .sort(function (a, b) { return b[0] - a[0] || b[1] - a[1] || b[2] - a[2]; });
    var top = ranked.filter(function (r) { return r[0] >= 2; }).slice(0, 3);
    if (top.length < 2) { top = top.concat(ranked.filter(function (r) { return r[0] < 2; }).slice(0, 2 - top.length)); }
    var box = el('div', 'gvt-ex');
    box.appendChild(el('div', 'gvt-cap', 'Примеры'));
    top.forEach(function (r) {
      var e = r[3];
      var forms = {};
      e.hits.forEach(function (h) { forms[h[0]] = h[1]; });
      var html = escapeHtml(e.el).replace(/[\u0370-\u03ff\u1f00-\u1fff]+/g, function (w) {
        var slot = forms[w.toLowerCase()];
        if (!slot) { return w; }
        var t = slot.split('.')[0];
        var p = slot.split('.')[1];
        var label = (TENSE_NAME[t] || t) + (PRONOUNS[p] ? ', ' + PRONOUNS[p] : (p ? ', ' + p : ''));
        return '<mark title="' + escapeHtml(label) + '">' + w + '</mark>';
      });
      var item = el('div', 'gvt-ex-item');
      item.appendChild(el('div', 'gvt-ex-el', html));
      item.appendChild(el('div', 'gvt-ex-tr', escapeHtml(e.tr)));
      var labels = e.hits.map(function (h) {
        var t = h[1].split('.')[0], p = h[1].split('.')[1];
        return escapeHtml(h[0]) + ' — ' + escapeHtml(TENSE_NAME[t] || t) + (PRONOUNS[p] ? ', ' + PRONOUNS[p] : '');
      });
      item.appendChild(el('div', 'gvt-ex-src', labels.join('; ') + ' · Tatoeba #' + e.id));
      box.appendChild(item);
    });
    return box;
  }

  // ------------------------------------------------------------------ уровень 3: лица

  function personFront(root, data) {
    var tense = data.Tense;
    var persons = PERSONS.filter(function (p) { return data['P' + p]; });
    var person = persons[rnd(persons.length)];
    var correct = data['P' + person];
    var dist = (data.DistractorsJSON || {})[person] || [];
    var options = shuffle([[correct, 'correct']].concat(pickDistractors(dist, 3, correct)));
    var st = store();
    st.clear();
    var state = { key: [data.Lemma, tense, 'person'].join('|'), person: person, options: options, choice: null };
    st.setItem('gvt', state);
    var def = PERSON_SLOTS[tense];
    var h = header(data, tense, def);
    h.appendChild(el('div', 'gvt-pron', escapeHtml(PRONOUNS[person])));
    root.appendChild(h);
    root.appendChild(hint(data));
    var box = el('div', 'gvt-options');
    options.forEach(function (o, i) {
      var b = el('button', 'gvt-opt', (def.prefix ? '<span class="aux">' + def.prefix + '</span> ' : '') + escapeHtml(o[0]));
      b.type = 'button';
      b.addEventListener('click', function (ev) {
        ev.preventDefault(); ev.stopPropagation();
        state.choice = i; st.setItem('gvt', state);
        Array.prototype.forEach.call(box.children, function (x) { x.classList.remove('chosen'); });
        b.classList.add('chosen');
        setTimeout(flip, 120);
      });
      box.appendChild(b);
    });
    root.appendChild(box);
  }

  function personBack(root, data) {
    var tense = data.Tense;
    var def = PERSON_SLOTS[tense];
    var state = store().getItem('gvt');
    if (!state || state.key !== [data.Lemma, tense, 'person'].join('|')) { state = null; }
    var person = state ? state.person : null;
    var h = header(data, tense, def);
    if (person) { h.appendChild(el('div', 'gvt-pron', escapeHtml(PRONOUNS[person]))); }
    root.appendChild(h);
    if (person) {
      root.appendChild(el('div', 'gvt-answer', (def.prefix ? '<span class="aux">' + def.prefix + '</span> ' : '') +
        escapeHtml(data['P' + person])));
      var box = el('div', 'gvt-result');
      if (state.choice == null) {
        box.appendChild(el('div', 'gvt-status none', 'вариант не выбран'));
      } else {
        var ok = state.options[state.choice][1] === 'correct';
        box.appendChild(el('div', 'gvt-status ' + (ok ? 'ok' : 'wrong'), ok ? '✅ верно' : '❌ неверно'));
        var list = el('div', 'gvt-options done');
        state.options.forEach(function (o, i) {
          var cls = 'gvt-opt' + (o[1] === 'correct' ? ' right' : '') + (i === state.choice && o[1] !== 'correct' ? ' chosen-wrong' : '');
          list.appendChild(el('div', cls, escapeHtml(o[0]) + (o[1] !== 'correct' ? ' <span class="cat">' + escapeHtml(o[1]) + '</span>' : '')));
        });
        box.appendChild(list);
      }
      root.appendChild(box);
    }
    root.appendChild(el('div', 'gvt-cap', escapeHtml(TENSE_NAME[tense] + ' · ' + TENSE_RU[tense])));
    root.appendChild(tenseTable(data.ParadigmJSON || {}, tense, person, def.prefix));
    if (data.Translation) { root.appendChild(el('div', 'gvt-tr', escapeHtml(data.Translation))); }
    root.appendChild(whyBlock(data, tense, def));
    root.appendChild(paradigmBlock(data, tense));
    root.appendChild(examplesBlock(data, def.ex, person ? tense + '.' + person : null));
  }

  // ------------------------------------------------------------------ точка входа

  G.render = function (root) {
    if (!root) { return; }
    var slot = root.getAttribute('data-slot');
    var mode = root.getAttribute('data-mode');
    var side = root.getAttribute('data-side');
    var data = readData(root);
    root.innerHTML = '';
    if (root.getAttribute('data-kind') === 'person') {
      if (!PERSON_SLOTS[data.Tense]) { root.textContent = 'неизвестное время ' + data.Tense; return; }
      if (side === 'front') { personFront(root, data); } else { personBack(root, data); }
      if (data._errors) { root.appendChild(el('div', 'gvt-err', 'ошибка данных: ' + data._errors.join(', '))); }
      return;
    }
    if (!SLOTS[slot]) { root.textContent = 'неизвестный слот ' + slot; return; }
    root.appendChild(header(data, slot));
    if (side === 'front') {
      root.appendChild(hint(data));
      if (mode === 'mcq') { frontMcq(root, data, slot); } else { frontType(root, data, slot); }
    } else {
      back(root, data, slot, mode);
    }
    if (data._errors) { root.appendChild(el('div', 'gvt-err', 'ошибка данных: ' + data._errors.join(', '))); }
  };

  window.GVT = G;
})();
