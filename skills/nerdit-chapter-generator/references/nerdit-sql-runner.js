/* NERDIT SQL runner — sql.js (SQLite compiled to WebAssembly).
 *
 * Lazy-loads the engine from CDN on the learner's first Run click, so a lesson
 * that is never run costs nothing at page load. Seeded per run from the
 * <script type="text/plain"> block named by the widget's data-seed, so the
 * learner always queries exactly the data shown on the page.
 *
 * Served by the website at /nerdit-sql-runner.js. Source of truth lives in the
 * nerdit plugin's references/ directory.
 *
 * Auto-graded exercises: a .nerdit-tryit box may optionally include
 * <script type="application/json" class="nerdit-tests"> with
 * {"hints": ["..."], "tests": [{"label": "...", "expectedColumns": [...], "expectedRows": [[...]]}]}
 * and a button calling nerditCheckSql(this).
 */
(function () {
  var esc = function (s) {
    return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  };

  var parseTests = function (box) {
    var el = box && box.querySelector('script.nerdit-tests');
    if (!el) return null;
    try {
      var raw = JSON.parse(el.textContent);
      if (Array.isArray(raw)) return { hints: [], tests: raw };
      if (raw && Array.isArray(raw.tests)) {
        return { hints: Array.isArray(raw.hints) ? raw.hints : [], tests: raw.tests };
      }
      return null;
    } catch (e) {
      return null;
    }
  };

  var renderTable = function (r) {
    var h = '<table class="nerdit-result-table"><thead><tr>';
    r.columns.forEach(function (c) { h += '<th>' + esc(c) + '</th>'; });
    h += '</tr></thead><tbody>';
    r.values.forEach(function (row) {
      h += '<tr>';
      row.forEach(function (v) { h += '<td>' + (v === null ? 'NULL' : esc(v)) + '</td>'; });
      h += '</tr>';
    });
    return h + '</tbody></table>';
  };

  var normCell = function (v) {
    return v === null || v === undefined ? 'NULL' : String(v).trim();
  };

  var evalSqlTest = function (r, t) {
    if (!r) {
      if (Array.isArray(t.expectedRows) && t.expectedRows.length === 0) return { pass: true, err: '' };
      return { pass: false, err: 'Query returned no rows.' };
    }
    if (Array.isArray(t.expectedColumns)) {
      var gotCols = r.columns.map(function (c) { return String(c).toLowerCase(); });
      var expCols = t.expectedColumns.map(function (c) { return String(c).toLowerCase(); });
      if (gotCols.length !== expCols.length || expCols.some(function (c, i) { return gotCols[i] !== c; })) {
        return { pass: false, err: 'Expected columns [' + t.expectedColumns.join(', ') + '], got [' + r.columns.join(', ') + ']' };
      }
    }
    if (t.expectedValue !== undefined) {
      var first = r.values && r.values[0] ? normCell(r.values[0][0]) : '';
      var okVal = first === normCell(t.expectedValue);
      return okVal ? { pass: true, err: '' } : { pass: false, err: 'Expected ' + normCell(t.expectedValue) + ', got ' + (first || '(empty)') };
    }
    if (typeof t.minRows === 'number' && r.values.length < t.minRows) {
      return { pass: false, err: 'Expected at least ' + t.minRows + ' row(s), got ' + r.values.length };
    }
    if (typeof t.maxRows === 'number' && r.values.length > t.maxRows) {
      return { pass: false, err: 'Expected at most ' + t.maxRows + ' row(s), got ' + r.values.length };
    }
    if (Array.isArray(t.expectedRows)) {
      if (r.values.length !== t.expectedRows.length) {
        return { pass: false, err: 'Expected ' + t.expectedRows.length + ' row(s), got ' + r.values.length };
      }
      for (var i = 0; i < t.expectedRows.length; i++) {
        var expRow = t.expectedRows[i];
        var gotRow = r.values[i] || [];
        if (gotRow.length !== expRow.length) {
          return { pass: false, err: 'Row ' + (i + 1) + ' column count mismatch' };
        }
        for (var j = 0; j < expRow.length; j++) {
          if (normCell(gotRow[j]) !== normCell(expRow[j])) {
            return { pass: false, err: 'Row ' + (i + 1) + ' expected ' + normCell(expRow[j]) + ', got ' + normCell(gotRow[j]) };
          }
        }
      }
    }
    return { pass: true, err: '' };
  };

  var withReadySql = function (btn, onReady) {
    var box = btn.closest('.nerdit-tryit');
    var status = box.querySelector('.nerdit-tryit-status');
    var out = box.querySelector('.nerdit-tryit-result');
    if (window.__nerditSQL) return onReady(window.__nerditSQL, box, status, out);
    status.textContent = 'Loading SQL engine…';
    var boot = function () {
      window.initSqlJs({ locateFile: function (f) { return 'https://cdnjs.cloudflare.com/ajax/libs/sql.js/1.10.2/' + f; } })
        .then(function (SQL) { window.__nerditSQL = SQL; onReady(SQL, box, status, out); });
    };
    if (window.initSqlJs) return boot();
    var s = document.createElement('script');
    s.src = 'https://cdnjs.cloudflare.com/ajax/libs/sql.js/1.10.2/sql-wasm.js';
    s.onload = boot;
    s.onerror = function () { status.textContent = 'Could not load the SQL engine. Check your internet connection.'; };
    document.head.appendChild(s);
  };

  if (typeof window.nerditRunSql !== "function") {
    window.nerditRunSql = function (btn) {
      withReadySql(btn, function (SQL, box, status, out) {
        try {
          var db = new SQL.Database();
          var seedEl = document.getElementById(box.getAttribute('data-seed'));
          if (seedEl) db.run(seedEl.textContent);
          var res = db.exec(box.querySelector('.nerdit-tryit-editor').value);
          status.textContent = '';
          if (!res.length) { out.innerHTML = '<div class="nerdit-tryit-empty">Query ran. No rows returned.</div>'; db.close(); return; }
          out.innerHTML = renderTable(res[res.length - 1]);
          db.close();
        } catch (e) {
          status.textContent = '';
          out.innerHTML = '<div class="nerdit-tryit-error">Error: ' + esc(e.message || e) + '</div>';
        }
      });
    };
  }

  if (typeof window.nerditCheckSql !== "function") {
    window.nerditCheckSql = function (btn) {
      var box = btn.closest('.nerdit-tryit');
      var spec = parseTests(box);
      if (!spec || !spec.tests.length) {
        if (typeof window.nerditRunSql === "function") window.nerditRunSql(btn);
        return;
      }
      withReadySql(btn, function (SQL, _box, status, out) {
        var query = box.querySelector('.nerdit-tryit-editor').value;
        var seedEl = document.getElementById(box.getAttribute('data-seed'));
        var lastResult = null;
        var outcomes = [];
        try {
          spec.tests.forEach(function (t) {
            var db = new SQL.Database();
            try {
              if (seedEl) db.run(seedEl.textContent);
              if (t.setupSql) db.run(t.setupSql);
              var res = db.exec(query);
              var r = res.length ? res[res.length - 1] : null;
              if (r) lastResult = r;
              var judged = evalSqlTest(r, t);
              outcomes.push({ label: String(t.label || 'Query check'), pass: judged.pass, err: judged.err });
            } catch (e) {
              outcomes.push({ label: String(t.label || 'Query check'), pass: false, err: String(e.message || e) });
            } finally {
              db.close();
            }
          });
          var passed = outcomes.filter(function (o) { return o.pass; }).length;
          var allOk = passed === outcomes.length;
          status.textContent = '';
          var html = '<div class="nerdit-test-summary ' + (allOk ? 'is-pass' : 'is-fail') + '">' +
            (allOk ? '✓ All ' + passed + '/' + outcomes.length + ' tests passed' : '✗ ' + passed + '/' + outcomes.length + ' tests passed') +
            '</div><ul class="nerdit-test-list">';
          outcomes.forEach(function (o) {
            html += '<li class="nerdit-test-row ' + (o.pass ? 'is-pass' : 'is-fail') + '">' +
              '<span>' + (o.pass ? '✓ PASS' : '✗ FAIL') + ' · ' + esc(o.label) + '</span>' +
              (!o.pass && o.err ? '<code>' + esc(o.err) + '</code>' : '') +
              '</li>';
          });
          html += '</ul>';
          if (lastResult) html += renderTable(lastResult);
          if (!allOk && spec.hints.length) {
            html += '<details class="nerdit-tryit-hints"><summary>Need a hint?</summary><ol>';
            spec.hints.forEach(function (h) { html += '<li>' + esc(h) + '</li>'; });
            html += '</ol></details>';
          }
          out.innerHTML = html;
        } catch (err) {
          status.textContent = '';
          out.innerHTML = '<div class="nerdit-tryit-error">Error: ' + esc(err.message || err) + '</div>';
        }
      });
    };
  }
})();
