(function () {
  const grid = document.getElementById("ex-grid");
  if (!grid) return;

  const newsId = grid.dataset.newsId;
  const specs = JSON.parse(grid.dataset.exercises || "[]");

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function panel(id) {
    return document.getElementById("ex-" + id);
  }

  function setLoading(id, force) {
    const el = panel(id);
    el.classList.add("is-loading");
    el.querySelector(".ex-body").innerHTML = force
      ? '<div class="pulse-load">Luodaan omaa versiota…</div>'
      : '<div class="pulse-load">Avataan välimuistista…</div>';
  }

  function setError(id, msg) {
    const el = panel(id);
    el.classList.remove("is-loading");
    el.querySelector(".ex-body").innerHTML =
      '<p class="ex-error">' + escapeHtml(msg) + "</p>";
  }

  function renderCards(data) {
    const rows = (data.cards || [])
      .map(function (c) {
        return (
          "<tr>" +
          "<td>" + escapeHtml(c.front) + "</td>" +
          '<td class="back">' + escapeHtml(c.back) + "</td>" +
          "<td>" + escapeHtml(c.example || "") + "</td>" +
          '<td class="note">' + escapeHtml(c.note || "") + "</td>" +
          "</tr>"
        );
      })
      .join("");
    return (
      intro(data) +
      "<table class=\"cards\"><thead><tr>" +
      "<th>Sana / ilmaus</th><th>Käännös</th><th>Esimerkki</th><th>Huomio</th>" +
      "</tr></thead><tbody>" +
      rows +
      "</tbody></table>"
    );
  }

  function renderQuiz(data) {
    const html = (data.questions || [])
      .map(function (q) {
        const answer = Number(q.answer);
        const opts = (q.options || [])
          .map(function (opt, j) {
            const cls = j === answer ? "opt is-key" : "opt";
            return '<div class="' + cls + '">' + escapeHtml(opt) + "</div>";
          })
          .join("");
        return (
          '<div class="q"><p>' +
          escapeHtml(q.q) +
          '</p><div class="opts">' +
          opts +
          "</div>" +
          (q.explain
            ? '<p class="explain">Opettajalle: ' + escapeHtml(q.explain) + "</p>"
            : "") +
          "</div>"
        );
      })
      .join("");
    return intro(data) + '<div class="quiz">' + html + "</div>";
  }

  function renderCloze(data) {
    const passages = (data.passages || [])
      .map(function (p) {
        const answers = p.answers || [];
        let n = 0;
        const text = escapeHtml(p.text || "").replace(/___/g, function () {
          const idx = n++;
          const key = escapeHtml(answers[idx] || "");
          return (
            '<input autocomplete="off" spellcheck="false">' +
            '<span class="blank-key">(' +
            key +
            ")</span>"
          );
        });
        const hints = (p.hints || []).map(escapeHtml).join(" · ");
        return (
          '<div class="cloze-item">' +
          '<div class="cloze-text">' +
          text +
          "</div>" +
          (hints ? '<p class="hint">Vinkit oppilaille: ' + hints + "</p>" : "") +
          "</div>"
        );
      })
      .join("");
    return intro(data) + passages;
  }

  function renderQa(data) {
    const items = (data.items || [])
      .map(function (it) {
        return (
          "<details open><summary>" +
          escapeHtml(it.prompt) +
          "</summary><p>Mallivastaus: " +
          escapeHtml(it.sample) +
          "</p></details>"
        );
      })
      .join("");
    const model = data.model_text
      ? '<div class="model-text">' + escapeHtml(data.model_text) + "</div>"
      : "";
    return intro(data) + model + '<div class="qa">' + items + "</div>";
  }

  function intro(data) {
    return data.intro
      ? '<p class="intro"><strong>Tehtävänanto:</strong> ' +
          escapeHtml(data.intro) +
          "</p>"
      : "";
  }

  const renderers = {
    cards: renderCards,
    quiz: renderQuiz,
    cloze: renderCloze,
    qa: renderQa,
  };

  function paint(id, ui, payload) {
    const el = panel(id);
    el.classList.remove("is-loading");
    const render = renderers[ui] || function (d) {
      return "<pre>" + escapeHtml(JSON.stringify(d, null, 2)) + "</pre>";
    };
    el.querySelector(".ex-body").innerHTML = render(payload || {});
  }

  function loadOne(id, force) {
    setLoading(id, force);
    const spec = specs.find(function (s) { return s.id === id; }) || {};
    const url =
      "/api/news/" +
      encodeURIComponent(newsId) +
      "/exercises/" +
      encodeURIComponent(id) +
      (force ? "?force=1" : "");
    return fetch(url, { method: force ? "POST" : "GET" })
      .then(function (res) {
        return res.json().then(function (body) {
          if (!res.ok || !body.ok) throw new Error(body.error || "Pyyntö epäonnistui");
          paint(id, body.ui || spec.ui, body.payload);
        });
      })
      .catch(function (err) {
        setError(id, err.message || String(err));
      });
  }

  function loadAll(force) {
    specs.forEach(function (s) {
      loadOne(s.id, force);
    });
  }

  function syncToggle(el) {
    const btn = el.querySelector(".toggle-answers");
    if (!btn) return;
    btn.textContent = el.classList.contains("answers-on")
      ? "Piilota vastaukset"
      : "Näytä vastaukset";
  }

  document.querySelectorAll(".regen").forEach(function (btn) {
    btn.addEventListener("click", function () {
      loadOne(btn.dataset.id, true);
    });
  });
  document.querySelectorAll(".toggle-answers").forEach(function (btn) {
    btn.addEventListener("click", function () {
      const el = btn.closest(".ex-panel");
      el.classList.toggle("answers-on");
      el.classList.toggle("answers-off");
      syncToggle(el);
    });
  });
  const regenAll = document.getElementById("regen-all");
  if (regenAll) {
    regenAll.addEventListener("click", function () {
      loadAll(true);
    });
  }

  loadAll(false);
})();
