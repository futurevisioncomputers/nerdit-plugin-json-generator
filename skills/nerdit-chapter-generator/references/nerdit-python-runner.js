/* NERDIT Python runner — Pyodide (CPython compiled to WebAssembly).
 *
 * Lazy-loads on the learner's first Run click; the first load takes a few
 * seconds and roughly 6 MB, so lessons warn the learner in one sentence.
 * NumPy, pandas, matplotlib and scikit-learn ship inside Pyodide; each run
 * loads whatever the learner's code imports before executing it.
 *
 * Served by the website at /nerdit-python-runner.js. Source of truth lives in
 * the nerdit plugin's references/ directory.
 *
 * Lesson datasets (plugin runners/python.md, Lesson data): a lesson may carry a recipe in
 * <script type="application/json" class="nerdit-dataset">. Before the first run on the
 * page the runner builds its CSV files inside Pyodide with the plugin's own generator
 * (/nerdit_world_gen.py), so pd.read_csv("orders.csv") works as on a real computer, and
 * adds a Download link per file under the first Try It. nerdit-plot-runner.js does the same.
 *
 * Auto-graded exercises: a .nerdit-tryit box may optionally include
 * <script type="application/json" class="nerdit-tests"> with
 * {"hints": ["..."], "tests": [{"label": "...", "assert": "expr"}]}
 * and a button calling nerditCheckPython(this).
 */
(function () {
  if (typeof window.nerditDatasetRecipe !== "function") {
    // The parsed recipe, or null when the page has none or its JSON is broken.
    window.nerditDatasetRecipe = function (root) {
      var el = (root || document).querySelector('script.nerdit-dataset');
      if (!el) return null;
      try {
        var recipe = JSON.parse(el.textContent);
        return recipe && typeof recipe === 'object' && !Array.isArray(recipe) ? recipe : null;
      } catch (e) {
        return null;
      }
    };
  }
  var DATA_ERROR = "Could not prepare this lesson's data. Check your internet connection and try again.";
  var BUILD = 'import json\njson.dumps(build_files(json.loads(_nerdit_recipe)))';
  var dataset = null; // { py, key, promise }: built once per page and Pyodide instance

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

  var friendlyError = function (msg) {
    var lines = String(msg).replace(/\s+$/, '').split('\n');
    var errLine = '', lineNo = '';
    for (var i = lines.length - 1; i >= 0; i--) {
      if (/^[A-Za-z_][A-Za-z_.]*(Error|Exception|Interrupt)\b/.test(lines[i].trim())) {
        errLine = lines[i].trim();
        break;
      }
    }
    for (var j = lines.length - 1; j >= 0; j--) {
      var m = lines[j].match(/File "<exec>", line (\d+)/);
      if (m) { lineNo = m[1]; break; }
    }
    if (!errLine) return String(msg);
    return (lineNo ? 'Line ' + lineNo + ' — ' : '') + errLine;
  };

  var addDownloads = function (files) {
    var anchor = document.querySelector('.nerdit-tryit');
    // A practice files box (practice files plan §11) is where this lesson's files download.
    if (!anchor || document.querySelector('.nerdit-files')) return;
    Object.keys(files).forEach(function (name) {
      var have = document.querySelectorAll('a.nerdit-dataset-download');
      for (var i = 0; i < have.length; i++) {
        if (have[i].getAttribute('download') === name) { anchor = have[i]; return; }
      }
      var a = document.createElement('a');
      a.className = 'nerdit-dataset-download';
      a.setAttribute('download', name);
      a.href = URL.createObjectURL(new Blob([files[name]], { type: 'text/csv' }));
      a.textContent = 'Download ' + name;
      anchor.parentNode.insertBefore(a, anchor.nextSibling);
      anchor = a;
    });
  };

  var prepareDataset = function (py) {
    var recipe = window.nerditDatasetRecipe(document);
    if (!recipe) return Promise.resolve(null);
    var key = document.querySelector('script.nerdit-dataset').textContent;
    if (dataset && dataset.py === py && dataset.key === key) {
      return dataset.promise.then(function (files) { addDownloads(files); return files; });
    }
    var promise = fetch('/nerdit_world_gen.py')
      .then(function (r) {
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return r.text();
      })
      .then(function (src) {
        var ns = py.toPy({});
        try {
          py.runPython(src, { globals: ns });
          ns.set('_nerdit_recipe', key);
          var files = JSON.parse(py.runPython(BUILD, { globals: ns }));
          Object.keys(files).forEach(function (name) { py.FS.writeFile(name, files[name]); });
          addDownloads(files);
          return files;
        } finally {
          if (ns && ns.destroy) ns.destroy();
        }
      });
    promise.catch(function () { if (dataset && dataset.promise === promise) dataset = null; });
    dataset = { py: py, key: key, promise: promise };
    return promise;
  };

  var withReadyPython = function (btn, onReady) {
    var box = btn.closest('.nerdit-tryit');
    var status = box.querySelector('.nerdit-tryit-status');
    var out = box.querySelector('.nerdit-tryit-result');
    var showError = function (text) {
      status.textContent = '';
      out.innerHTML = '<div class="nerdit-tryit-output error"></div>';
      out.firstChild.textContent = text;
    };
    var run = function (py) {
      var code = box.querySelector('.nerdit-tryit-editor').value;
      status.textContent = 'Preparing…';
      prepareDataset(py).then(
        function () {
          status.textContent = 'Loading packages…';
          py.loadPackagesFromImports(code).then(
            function () { onReady(py, box, code, status, out); },
            function () { showError('Could not load the Python packages this code needs. Check your internet connection and try again.'); }
          );
        },
        function () { showError(DATA_ERROR); }
      );
    };
    if (window.__nerditPy) return run(window.__nerditPy);
    status.textContent = 'Loading Python… (first run takes a few seconds)';
    var boot = function () {
      window.loadPyodide({ indexURL: 'https://cdn.jsdelivr.net/pyodide/v0.26.2/full/' })
        .then(function (py) { window.__nerditPy = py; run(py); })
        .catch(function () { status.textContent = 'Could not start Python. Check your internet connection.'; });
    };
    if (window.loadPyodide) return boot();
    var s = document.createElement('script');
    s.src = 'https://cdn.jsdelivr.net/pyodide/v0.26.2/full/pyodide.js';
    s.onload = boot;
    s.onerror = function () { status.textContent = 'Could not load Python. Check your internet connection.'; };
    document.head.appendChild(s);
  };

  if (typeof window.nerditRunPython !== "function") {
    window.nerditRunPython = function (btn) {
      withReadyPython(btn, function (py, _box, code, status, out) {
        var show = function (text, isError) {
          status.textContent = '';
          out.innerHTML = '<div class="nerdit-tryit-output' + (isError ? ' error' : '') + '"></div>';
          out.firstChild.textContent = text === '' ? '(no output — did you forget print()?)' : text;
        };
        var buf = [];
        var collect = { batched: function (s) { buf.push(s); } };
        py.setStdout(collect);
        py.setStderr(collect);
        var ns = py.toPy({});
        try {
          py.runPython(code, { globals: ns });
          show(buf.join('\n'), false);
        } catch (err) {
          show((buf.length ? buf.join('\n') + '\n' : '') + friendlyError(err.message || err), true);
        } finally {
          py.setStdout({});
          py.setStderr({});
          if (ns && ns.destroy) ns.destroy();
        }
      });
    };
  }

  if (typeof window.nerditCheckPython !== "function") {
    var TEST_EVAL =
      'import json\n' +
      '_nerdit_outcomes = []\n' +
      'for _t in json.loads(_nerdit_tests_json):\n' +
      '    _lbl = str(_t.get("label") or "Test")\n' +
      '    _expr = str(_t.get("assert") or "").strip()\n' +
      '    try:\n' +
      '        _ok = bool(eval(_expr, globals(), globals())) if _expr else False\n' +
      '        _nerdit_outcomes.append({"label": _lbl, "pass": _ok, "err": "" if _ok else "Assertion returned False"})\n' +
      '    except Exception as _exc:\n' +
      '        _nerdit_outcomes.append({"label": _lbl, "pass": False, "err": type(_exc).__name__ + ": " + str(_exc)})\n' +
      'json.dumps(_nerdit_outcomes)';

    window.nerditCheckPython = function (btn) {
      var box = btn.closest('.nerdit-tryit');
      var spec = parseTests(box);
      if (!spec || !spec.tests.length) {
        if (typeof window.nerditRunPython === "function") window.nerditRunPython(btn);
        return;
      }
      withReadyPython(btn, function (py, _box, code, status, out) {
        var buf = [];
        var collect = { batched: function (s) { buf.push(s); } };
        py.setStdout(collect);
        py.setStderr(collect);
        var ns = py.toPy({});
        try {
          py.runPython(code, { globals: ns });
          ns.set('_nerdit_tests_json', JSON.stringify(spec.tests));
          var outcomes = JSON.parse(py.runPython(TEST_EVAL, { globals: ns }));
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
          if (buf.length) {
            html += '<div class="nerdit-tryit-output">' + esc(buf.join('\n')) + '</div>';
          }
          if (!allOk && spec.hints.length) {
            html += '<details class="nerdit-tryit-hints"><summary>Need a hint?</summary><ol>';
            spec.hints.forEach(function (h) { html += '<li>' + esc(h) + '</li>'; });
            html += '</ol></details>';
          }
          out.innerHTML = html;
        } catch (err) {
          status.textContent = '';
          out.innerHTML = '<div class="nerdit-tryit-output error">' +
            esc((buf.length ? buf.join('\n') + '\n' : '') + friendlyError(err.message || err)) +
            '</div>';
        } finally {
          py.setStdout({});
          py.setStderr({});
          if (ns && ns.destroy) ns.destroy();
        }
      });
    };
  }
})();
