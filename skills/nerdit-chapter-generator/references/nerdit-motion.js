/* NERDIT motion visuals ("nerdit-motion", owner 2026-12-09): a lesson process shown happening.
 * Contract: references/motion.md. Checker: scripts/check_motion.py. Styles: §M in css9-simple.css.
 *
 * <div class="nerdit-motion" data-style="…"> holds <script type="application/json" class="nerdit-motion-spec">
 * and <ol class="nerdit-motion-fallback"> (the plain-text version). This file draws the spec in one of four
 * styles (bands, journey, data, story), hides the fallback, and adds Play/Pause, Back, Next, Replay.
 * A spec it cannot read leaves the fallback visible and marks the block data-motion-error.
 *
 * Loaded once per lesson with <script src="/nerdit-motion.js">; the classroom re-runs that script on every
 * lesson, so a second load only mounts new blocks and stops visuals whose lesson is gone.
 * Lesson text is only ever set with textContent; innerHTML is used for this file's own icon drawings.
 */
(function () {
  if (window.nerditMotion) { window.nerditMotion.mount(document); return; }

  var STEP_MS = 1200;
  var TOKENS = ['--nb', '--green', '--orange', '--amber'];

  var ICONS = {
    table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 10h18M3 15h18M9 4v16"/>',
    chart: '<path d="M3 3v18h18"/><path d="M7 15l4-4 3 3 5-6"/>',
    bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    check: '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2z"/><path d="M4 19V5"/>',
    code: '<path d="M8 8l-5 4 5 4M16 8l5 4-5 4M14 4l-4 16"/>',
    briefcase: '<rect x="3" y="7" width="18" height="13" rx="2"/><path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2M3 13h18"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    target: '<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1.5"/>',
    filter: '<path d="M3 4h18l-7 8v6l-4 2v-8z"/>',
    database: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5"/><path d="M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
    file: '<path d="M6 2h8l5 5v15H6z"/><path d="M14 2v5h5"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-6 8-6s8 2 8 6"/>',
    cloud: '<path d="M7 18h10a4 4 0 0 0 0-8 6 6 0 0 0-11.5 1.5A3.5 3.5 0 0 0 7 18z"/>',
    terminal: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M7 9l3 3-3 3M12 15h5"/>',
    globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
    lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>',
    play: '<circle cx="12" cy="12" r="9"/><path d="M10 8l6 4-6 4z"/>',
    loop: '<path d="M17 2l3 3-3 3"/><path d="M4 11V9a4 4 0 0 1 4-4h12"/><path d="M7 22l-3-3 3-3"/><path d="M20 13v2a4 4 0 0 1-4 4H4"/>',
    decision: '<path d="M12 2l10 10-10 10L2 12z"/><path d="M12 8v5M12 16v.5"/>',
    group: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    merge: '<path d="M4 4l8 8 8-8M12 12v9"/>',
    split: '<path d="M3 12h6"/><path d="M9 12l5-6h7"/><path d="M9 12l5 6h7"/>',
    screen: '<rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9L7 7M17 17l2.1 2.1M4.9 19.1L7 17M17 7l2.1-2.1"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M16 16l5 5"/>',
    list: '<path d="M9 6h12M9 12h12M9 18h12"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',
    key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 6l3 3M14 9l2 2"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>'
  };

  // Flat line characters in token colours (no skin or hair colours: a seventh colour is decoration).
  var FACE = '<circle cx="30" cy="24" r="14" fill="var(--white)" stroke="var(--tx)" stroke-width="2"/>' +
    '<circle cx="25" cy="25" r="1.8" fill="var(--tx)"/><circle cx="35" cy="25" r="1.8" fill="var(--tx)"/>' +
    '<path d="M25.5 31c2.5 2 6.5 2 9 0" stroke="var(--tx)" stroke-width="1.8" fill="none" stroke-linecap="round"/>';
  var CAST = {
    analyst: FACE + '<path d="M16 22c0-10 6-15 14-15s14 5 14 15c-3-5-8-7-14-7s-11 2-14 7z" fill="var(--tx)"/>' +
      '<rect x="12" y="42" width="36" height="36" rx="14" fill="var(--green)" stroke="var(--tx)" stroke-width="2"/>' +
      '<rect x="20" y="56" width="20" height="13" rx="2" fill="var(--bg-soft)" stroke="var(--tx)" stroke-width="1.5"/>',
    owner: FACE + '<circle cx="30" cy="7" r="5" fill="var(--tx)"/><path d="M16 23c0-9 6-14 14-14s14 5 14 14c-4-4-9-6-14-6s-10 2-14 6z" fill="var(--tx)"/>' +
      '<rect x="12" y="42" width="36" height="36" rx="14" fill="var(--orange)" stroke="var(--tx)" stroke-width="2"/>' +
      '<rect x="21" y="50" width="18" height="24" rx="3" fill="var(--white)" stroke="var(--tx)" stroke-width="1.5"/>',
    robot: '<line x1="30" y1="5" x2="30" y2="14" stroke="var(--tx)" stroke-width="2.5"/>' +
      '<circle cx="30" cy="5" r="3.5" fill="var(--amber)" stroke="var(--tx)" stroke-width="1.5"/>' +
      '<rect x="11" y="14" width="38" height="29" rx="10" fill="var(--nb)" stroke="var(--tx)" stroke-width="2"/>' +
      '<circle cx="23" cy="28" r="5.5" fill="var(--white)"/><circle cx="37" cy="28" r="5.5" fill="var(--white)"/>' +
      '<circle cx="24" cy="28" r="2.4" fill="var(--tx)"/><circle cx="38" cy="28" r="2.4" fill="var(--tx)"/>' +
      '<path d="M24 36c3 2 9 2 12 0" stroke="var(--white)" stroke-width="2" fill="none" stroke-linecap="round"/>' +
      '<rect x="15" y="46" width="30" height="31" rx="9" fill="var(--bg-soft)" stroke="var(--tx)" stroke-width="2"/>' +
      '<rect x="21" y="53" width="18" height="11" rx="2" fill="var(--white)" stroke="var(--tx)" stroke-width="1.5"/>'
  };
  var CAST_TOKEN = { analyst: '--green', owner: '--orange', robot: '--nb' };

  var registry = [];

  // ------------------------------------------------------------------ small DOM helpers
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }
  function tok(i) { return 'var(' + TOKENS[i % TOKENS.length] + ')'; }
  function colour(n, value) { n.style.setProperty('--c', value); return n; }
  function icon(name) {
    var s = el('span', 'nm-ic');
    s.innerHTML = '<svg class="nm-icon" viewBox="0 0 24 24" aria-hidden="true">' + (ICONS[name] || ICONS.check) + '</svg>';
    return s;
  }
  function each(list, fn) { Array.prototype.forEach.call(list || [], fn); }
  function texts(label, note) {
    var t = el('div', 'nm-txt');
    t.appendChild(el('b', 'nm-label', label));
    if (note) t.appendChild(el('small', 'nm-note', note));
    return t;
  }
  function cellText(v) { return v === null || v === undefined || v === '' ? '—' : String(v); }

  function picture(p) {
    var box = el('div', 'nm-pic nm-pic-' + (p && p.type));
    if (!p) return box;
    if (p.type === 'split') {
      var total = 0;
      each(p.parts, function (x) { total += Number(x.value) || 0; });
      each(p.parts, function (x, i) {
        var part = el('span', 'nm-part', x.value + ' ' + x.label);
        part.style.width = (total ? Math.max(12, Math.round(100 * x.value / total)) : 50) + '%';
        if (i === 0) part.className += ' nm-part-main';
        box.appendChild(part);
      });
    } else if (p.type === 'dots-line') {
      box.innerHTML = '<svg class="nm-dl" viewBox="0 0 150 44" aria-hidden="true"><g class="nm-dl-dots">' +
        '<circle cx="12" cy="37" r="3"/><circle cx="28" cy="30" r="3"/><circle cx="40" cy="34" r="3"/>' +
        '<circle cx="57" cy="25" r="3"/><circle cx="72" cy="27" r="3"/><circle cx="88" cy="18" r="3"/>' +
        '<circle cx="104" cy="20" r="3"/><circle cx="120" cy="11" r="3"/><circle cx="138" cy="9" r="3"/></g>' +
        '<path class="nm-dl-line" pathLength="1" d="M6 39 L144 6"/></svg>';
    } else if (p.type === 'squares') {
      for (var i = 0; i < p.total; i++) box.appendChild(el('i', i < p.right ? 'nm-sq-ok' : 'nm-sq-no'));
    } else if (p.type === 'chip') {
      box.appendChild(el('span', 'nm-chip', p.text));
    } else if (p.type === 'code') {
      box.appendChild(el('code', 'nm-code', p.text));
    } else if (p.type === 'mini-table') {
      each(p.rows, function (r) {
        var row = el('div', 'nm-mini-row');
        each(r, function (c) { row.appendChild(el('span', 'nm-mini-cell', cellText(c))); });
        box.appendChild(row);
      });
    }
    return box;
  }

  // ------------------------------------------------------------------ renderers
  // Each returns { el, steps: [fn], reset: fn, relayout?: fn }. reset() puts the drawing back to "nothing shown";
  // steps[i]() adds what step i shows. The player rebuilds any earlier state by reset + replaying steps.

  function renderBands(spec) {
    var root = el('div', 'nm-bands');
    if (spec.title) root.appendChild(el('div', 'nm-title', spec.title));
    var bands = [];
    each(spec.stages, function (stage, i) {
      var wrap = el('div', 'nm-band-wrap');
      if (i > 0) wrap.appendChild(el('div', 'nm-down'));
      var band = colour(el('div', 'nm-band'), tok(i));
      var head = el('div', 'nm-bhead');
      head.appendChild(el('span', 'nm-num', i + 1));
      head.appendChild(el('span', 'nm-blabel', stage.label));
      if (stage.note) head.appendChild(el('span', 'nm-bnote', stage.note));
      band.appendChild(head);
      var row = el('div', 'nm-steps');
      each(stage.steps, function (step, j) {
        if (j > 0) row.appendChild(el('span', 'nm-arrow'));
        var box = el('div', 'nm-box');
        box.style.setProperty('--i', String(j));
        box.appendChild(icon(step.icon));
        var t = texts(step.label, step.note);
        if (step.picture) t.appendChild(picture(step.picture));
        box.appendChild(t);
        row.appendChild(box);
      });
      band.appendChild(row);
      wrap.appendChild(band);
      root.appendChild(wrap);
      bands.push(wrap);
    });
    return {
      el: root,
      reset: function () { each(bands, function (b) { b.classList.remove('nm-on'); }); },
      steps: bands.map(function (b) { return function () { b.classList.add('nm-on'); }; })
    };
  }

  function journeyVisits(stations, loop) {
    var visits = [], decided = false, i = 0, n = stations.length;
    while (i < n) {
      var st = stations[i];
      if (loop && i === loop.from) {
        each(loop.items, function (item) {
          for (var j = loop.from; j <= loop.to; j++) visits.push({ s: j, badge: item });
        });
        i = loop.to + 1;
        continue;
      }
      if (st.test !== undefined && st.test !== null) {
        if (!decided) {
          if (st.passes) {
            decided = true;
            var skips = [];
            for (var k = i + 1; k < n; k++) if (stations[k].test !== undefined && stations[k].test !== null) skips.push(k);
            visits.push({ s: i, badge: st.result || st.badge, skips: skips });
          } else {
            visits.push({ s: i, badge: st.badge });
          }
        }
      } else {
        visits.push({ s: i, badge: st.badge });
      }
      i++;
    }
    return visits;
  }

  function renderJourney(spec) {
    var root = el('div', 'nm-journey');
    var road = el('div', 'nm-road');
    var fill = el('div', 'nm-road-fill');
    road.appendChild(fill);
    root.appendChild(road);
    var n = spec.stations.length, groups = Math.min(3, n);
    var stationEls = spec.stations.map(function (st, i) {
      var s = colour(el('div', 'nm-station'), tok(Math.floor(i * groups / n)));
      var dot = el('span', 'nm-dot');
      dot.appendChild(icon(st.icon));
      s.appendChild(dot);
      var t = texts(st.label, st.note);
      if (st.test !== undefined && st.test !== null && st.test !== 'else') t.appendChild(el('code', 'nm-test', st.test));
      if (st.picture) t.appendChild(picture(st.picture));
      t.appendChild(el('span', 'nm-slot')); // the token's badge lands here, under the text, never on it
      s.appendChild(t);
      root.appendChild(s);
      return s;
    });
    var token = el('div', 'nm-token');
    var tdot = el('span', 'nm-tdot');
    tdot.appendChild(icon(spec.traveller && spec.traveller.icon));
    tdot.setAttribute('title', (spec.traveller && spec.traveller.label) || '');
    token.appendChild(tdot);
    var badge = el('span', 'nm-badge');
    token.appendChild(badge);
    root.appendChild(token);
    var visits = journeyVisits(spec.stations, spec.loop && !Array.isArray(spec.loop) ? spec.loop : null);
    var current = 0;
    function place() {
      var s = stationEls[current], slot = s && s.querySelector('.nm-slot');
      token.style.setProperty('--ty', (s ? s.offsetTop : 0) + 'px');
      badge.style.setProperty('--bx', (slot ? slot.offsetLeft : 0) + 'px');
      badge.style.setProperty('--by', (slot ? slot.offsetTop : 0) + 'px');
    }
    return {
      el: root,
      relayout: place,
      reset: function () {
        each(stationEls, function (s) { s.classList.remove('nm-on', 'nm-here', 'nm-pass', 'nm-fail', 'nm-skipped'); });
        badge.textContent = '';
        token.classList.remove('nm-on');
        current = 0;
        place();
        fill.style.setProperty('--p', '0');
      },
      steps: visits.map(function (v, k) {
        return function () {
          each(stationEls, function (s) { s.classList.remove('nm-here'); });
          var s = stationEls[v.s], st = spec.stations[v.s];
          s.classList.add('nm-on', 'nm-here');
          if (st.test !== undefined && st.test !== null) s.classList.add(st.passes ? 'nm-pass' : 'nm-fail');
          each(v.skips, function (i) { stationEls[i].classList.add('nm-skipped'); });
          badge.textContent = v.badge === undefined ? '' : String(v.badge);
          token.classList.add('nm-on');
          current = v.s;
          place();
          fill.style.setProperty('--p', String((k + 1) / visits.length));
        };
      })
    };
  }

  function table(columns, rows, cls) {
    var t = el('div', 'nm-table' + (cls ? ' ' + cls : ''));
    var head = el('div', 'nm-head');
    each(columns, function (c) { head.appendChild(el('span', 'nm-cell', c)); });
    head.appendChild(el('span', 'nm-tagcell'));
    t.appendChild(head);
    var out = { el: t, rows: [], cells: [], tags: [], head: head };
    each(rows, function (r) { addRow(out, r); });
    return out;
  }
  function addRow(model, r, tag) {
    var row = el('div', 'nm-row');
    var cells = [];
    each(r, function (c) {
      var cell = el('span', 'nm-cell' + (c === null || c === '' ? ' nm-blank' : ''), cellText(c));
      cells.push(cell);
      row.appendChild(cell);
    });
    var tagCell = el('span', 'nm-tagcell');
    if (tag) tagCell.appendChild(el('span', 'nm-tag', tag));
    row.appendChild(tagCell);
    model.el.appendChild(row);
    model.rows.push(row);
    model.cells.push(cells);
    model.tags.push(tagCell);
    return row;
  }

  function renderData(spec) {
    var root = el('div', 'nm-data');
    var caption = el('div', 'nm-caption');
    caption.setAttribute('aria-live', 'polite');
    var holder = el('div', 'nm-tables');
    var extra = el('div', 'nm-extra');
    root.appendChild(caption);
    root.appendChild(holder);
    root.appendChild(extra);
    var model;
    function sub(t, cls, label) {
      var wrap = el('div', 'nm-sub ' + cls);
      if (label) wrap.appendChild(el('div', 'nm-sublabel', label));
      wrap.appendChild(table(t.columns, t.rows).el);
      extra.appendChild(wrap);
    }
    var ops = {
      fill: function (o) { var c = model.cells[o.row][o.col]; c.textContent = cellText(o.value); c.classList.remove('nm-blank'); c.classList.add('nm-changed'); },
      set: function (o) { var c = model.cells[o.row][o.col]; c.textContent = cellText(o.value); c.classList.add('nm-changed'); },
      strike: function (o) { model.rows[o.row].classList.add('nm-struck', 'nm-gone'); }, // CSS collapses it after the strike shows
      tag: function (o) {
        each(o.rows, function (r) { var t = model.tags[r]; t.textContent = ''; t.appendChild(el('span', 'nm-tag', o.tag)); });
      },
      highlight: function (o) {
        each(o.rows, function (r) { model.rows[r].classList.add('nm-hl'); });
        each(o.cols, function (c) {
          model.head.children[c].classList.add('nm-hl');
          each(model.cells, function (cells) { cells[c].classList.add('nm-hl'); });
        });
      },
      group: function (o) {
        var seen = [];
        each(model.cells, function (cells, r) {
          var key = cells[o.by].textContent, g = seen.indexOf(key);
          if (g < 0) { seen.push(key); g = seen.length - 1; }
          var row = colour(model.rows[r], tok(g + 1));
          row.classList.add('nm-grouped');
        });
        sub(o.result, 'nm-result', '');
      },
      add: function (o) { addRow(model, o.row, o.tag).classList.add('nm-new'); },
      result: function (o) { sub(o, 'nm-result', ''); },
      join: function (o) { sub(o['with'], 'nm-with', ''); sub(o.result, 'nm-result', o.how + ' join on ' + o.on); }
    };
    return {
      el: root,
      reset: function () {
        holder.textContent = '';
        extra.textContent = '';
        caption.textContent = '';
        model = table(spec.columns, spec.rows);
        holder.appendChild(model.el);
      },
      steps: spec.steps.map(function (step) {
        return function () {
          caption.textContent = step.caption;
          each(step.ops, function (o) { if (ops[o.op]) ops[o.op](o); });
        };
      })
    };
  }

  function renderStory(spec) {
    var root = el('div', 'nm-story');
    var names = {};
    each(spec.cast, function (c) { names[c.id] = c.name; });
    var panels = spec.panels.map(function (p, i) {
      var panel = colour(el('div', 'nm-panel'), 'var(' + (CAST_TOKEN[p.who] || TOKENS[i % 4]) + ')');
      var who = el('div', 'nm-who');
      var art = el('span', 'nm-cast');
      art.innerHTML = '<svg viewBox="0 0 60 80" aria-hidden="true">' + (CAST[p.who] || CAST.analyst) + '</svg>';
      who.appendChild(art);
      who.appendChild(el('span', 'nm-name', names[p.who] || ''));
      panel.appendChild(who);
      var main = el('div', 'nm-main');
      main.appendChild(el('div', 'nm-bubble', p.says));
      var props = el('div', 'nm-props');
      each(p.props, function (pr) {
        if (pr.icon) props.appendChild(icon(pr.icon));
        else if (pr.chip) props.appendChild(el('span', 'nm-chip', pr.chip));
        else if (pr.stamp) props.appendChild(el('span', 'nm-stamp', pr.stamp));
        else if (pr.picture) props.appendChild(picture(pr.picture));
      });
      if (props.childNodes.length) main.appendChild(props);
      panel.appendChild(main);
      root.appendChild(panel);
      return panel;
    });
    return {
      el: root,
      reset: function () { each(panels, function (p) { p.classList.remove('nm-on'); }); },
      steps: panels.map(function (p) { return function () { p.classList.add('nm-on'); }; })
    };
  }

  var RENDER = { bands: renderBands, journey: renderJourney, data: renderData, story: renderStory };
  var NEEDS = { bands: ['stages'], journey: ['stations'], data: ['columns', 'rows', 'steps'], story: ['cast', 'panels'] };

  function readSpec(block) {
    var script = block.querySelector('script.nerdit-motion-spec');
    if (!script) throw new Error('no spec');
    var spec = JSON.parse(script.textContent);
    if (!spec || spec.v !== 1) throw new Error('unsupported spec version');
    if (!RENDER[spec.style]) throw new Error('unknown style ' + spec.style);
    each(NEEDS[spec.style], function (k) {
      if (!Array.isArray(spec[k]) || !spec[k].length) throw new Error('missing ' + k);
    });
    return { spec: spec, script: script };
  }

  // ------------------------------------------------------------------ player
  function Player(block, view, ui) {
    var m = view.steps.length, index = 0, timer = null, playing = false, touched = false;
    function render() {
      ui.count.textContent = 'Step ' + index + ' of ' + m;
      ui.back.disabled = index <= 1;
      ui.next.disabled = index >= m;
      ui.play.textContent = playing ? 'Pause' : 'Play';
      ui.play.setAttribute('aria-pressed', playing ? 'true' : 'false');
    }
    function jump(n) {
      ui.root.classList.add('nm-instant');
      view.reset();
      for (var i = 0; i < n; i++) view.steps[i]();
      index = n;
      void ui.root.offsetWidth; // apply the instant state before transitions come back
      ui.root.classList.remove('nm-instant');
      render();
    }
    function stopTimer() { if (timer) { clearTimeout(timer); timer = null; } }
    function pause() { stopTimer(); playing = false; render(); }
    function tick() {
      timer = null;
      if (!block.isConnected) { playing = false; return; }
      if (index < m) { view.steps[index](); index++; }
      if (index >= m) { playing = false; render(); return; }
      render();
      timer = setTimeout(tick, STEP_MS);
    }
    function play() {
      if (index >= m) jump(1);
      stopTimer();
      playing = true;
      render();
      timer = setTimeout(tick, STEP_MS);
    }
    // Any button press means the learner is driving: autoplay must not take over later.
    ui.play.addEventListener('click', function () { touched = true; if (playing) pause(); else play(); });
    ui.next.addEventListener('click', function () {
      touched = true;
      pause();
      if (index < m) { view.steps[index](); index++; render(); }
    });
    ui.back.addEventListener('click', function () { touched = true; pause(); if (index > 1) jump(index - 1); });
    ui.replay.addEventListener('click', function () { touched = true; jump(1); play(); });
    return { jump: jump, play: play, stop: stopTimer, last: m, touched: function () { return touched; } };
  }

  function controls() {
    var bar = el('div', 'nm-controls');
    function button(name, text, label) {
      var b = el('button', 'nm-btn nm-btn-' + name, text);
      b.type = 'button';
      b.setAttribute('data-nm', name);
      if (label) b.setAttribute('aria-label', label);
      bar.appendChild(b);
      return b;
    }
    var ui = {
      bar: bar,
      play: button('play', 'Play'),
      back: button('back', 'Back', 'Previous step'),
      next: button('next', 'Next', 'Next step'),
      replay: button('replay', 'Replay', 'Replay from the start')
    };
    ui.count = el('span', 'nm-count');
    ui.count.setAttribute('aria-live', 'polite');
    bar.appendChild(ui.count);
    return ui;
  }

  function reducedMotion() {
    return typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  function fail(block, reason) {
    block.setAttribute('data-motion-error', reason);
    if (window.console && console.warn) console.warn('nerdit-motion: ' + reason);
  }

  function setup(block) {
    var read, view;
    try {
      read = readSpec(block);
      view = RENDER[read.spec.style](read.spec);
      if (!view.steps.length) throw new Error('nothing to show');
    } catch (e) {
      fail(block, (e && e.message) || 'unreadable spec');
      return;
    }
    var spec = read.spec;
    var ui = controls();
    var root = el('div', 'nm-root');
    var stage = el('div', 'nm-stage');
    stage.setAttribute('role', 'img');
    stage.setAttribute('aria-label', spec.label || '');
    stage.appendChild(view.el);
    root.appendChild(stage);
    root.appendChild(ui.bar);
    ui.root = root;
    read.script.parentNode.insertBefore(root, read.script.nextSibling);
    var fallback = block.querySelector('.nerdit-motion-fallback');
    if (fallback) fallback.hidden = true;
    block.classList.add('nm-style-' + spec.style);
    block.setAttribute('data-motion-ready', '1');

    function setWide() {
      block.classList.toggle('nm-wide', block.clientWidth >= 600);
      if (view.relayout) view.relayout();
    }
    setWide();
    var player = Player(block, view, ui);
    var ro = null, io = null;
    if (typeof ResizeObserver === 'function') { ro = new ResizeObserver(setWide); ro.observe(block); }
    if (reducedMotion()) {
      player.jump(player.last);
    } else {
      player.jump(1);
      if (typeof IntersectionObserver === 'function') {
        // Start when 40% of the visual shows, or when it fills half the screen:
        // a tall visual on a small phone can never reach 40%.
        io = new IntersectionObserver(function (entries) {
          each(entries, function (e) {
            if (!io || !e.isIntersecting) return;
            var screen = e.rootBounds ? e.rootBounds.height : window.innerHeight;
            if (e.intersectionRatio < 0.4 && e.intersectionRect.height < 0.5 * screen) return;
            io.disconnect(); io = null;
            if (!player.touched()) player.play();
          });
        }, { threshold: [0, 0.1, 0.2, 0.3, 0.4] });
        io.observe(block);
      } else {
        player.play();
      }
    }
    registry.push({
      block: block,
      stop: function () { player.stop(); if (ro) ro.disconnect(); if (io) io.disconnect(); }
    });
  }

  function prune() {
    registry = registry.filter(function (entry) {
      if (entry.block.isConnected) return true;
      entry.stop();
      return false;
    });
  }

  function mount(root) {
    prune();
    var scope = root && root.querySelectorAll ? root : document;
    each(scope.querySelectorAll('.nerdit-motion'), function (block) {
      if (block.hasAttribute('data-motion-ready') || block.hasAttribute('data-motion-error')) return;
      setup(block);
    });
  }

  window.nerditMotion = { version: '1', icons: Object.keys(ICONS), mount: mount };
  mount(document);
  // The loader sits after a lesson's first block. In a page the browser is still parsing (not the
  // classroom, which injects the whole lesson first), later blocks arrive after this line has run.
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', function () { mount(document); });
  }
})();
