(function () {
  "use strict";

  const DATA = window.__ARCHITECT_DATA__ || { sections: [], questions: [], meta: {} };
  const README_MD = window.__README_MD__ || "";
  const CRYPTO_INFO = window.__CRYPTO_INFO__ || { alg: "SHA256-CTR-HMAC" };

  const STORAGE_KEY = "fs_arch_progress_v1";
  const state = loadProgress();
  let activeTab = state.activeTab || (DATA.sections[0] ? DATA.sections[0].id : "summary");
  let activeVideoBySection = {};
  let allCourseVideoSelected = null;
  let showAllVideos = false;
  let videoPrivacyMode = false;
  let speakingVideoKey = null;
  let activeDiagramBySection = {};
  let pageByScope = {};
  let filtersByScope = {};
  let botPinned = false;
  let botHoverTimer = null;
  let botMessages = [
    {
      role: "assistant",
      mode: "JSON DB + RAG Ready",
      confidence: 1.0,
      proxy_used: false,
      text:
        "Hello! I am your **Dynamic ML/RAG + Invisible Proxy Architect Bot**.\n\n" +
        "- Ask anything about **React 19, FastAPI, Aurora/RDS, AWS Architecture, or Databricks & Storage**.\n" +
        "- I query the **250+ entry JSON DB** & **Website RAG** first, and if a topic isn't covered locally, my **Invisible Proxy Web Search** fetches live references and auto-learns into the JSON DB.\n" +
        "- Click **Download JSON DB** anytime to export the full Q&A knowledge base.",
      sources: [],
    },
  ];

  function loadProgress() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        return {
          answers: parsed.answers || {},
          bookmarks: parsed.bookmarks || {},
          activeTab: parsed.activeTab || "react",
        };
      }
    } catch (_) {}
    return { answers: {}, bookmarks: {}, activeTab: "react" };
  }

  function saveProgress() {
    try {
      state.activeTab = activeTab;
      localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    } catch (_) {}
  }

  function escHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function formatInlineMd(text) {
    let s = escHtml(text);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
    s = s.replace(/(^|[^_])_([^_\n]+)_/g, "$1<em>$2</em>");
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
    s = s.replace(/\[([^\]]+)\]\(#([^)]+)\)/g, '<a href="#$2" data-scroll="$2">$1</a>');
    return s;
  }

  function renderMarkdown(md) {
    const lines = String(md || "").replace(/\r\n/g, "\n").split("\n");
    const out = [];
    const toc = [];
    let inCode = false;
    let codeBuf = [];
    let inList = false;
    let inTable = false;
    let tableRows = [];

    function flushList() {
      if (inList) {
        out.push("</ul>");
        inList = false;
      }
    }
    function flushTable() {
      if (!inTable) return;
      let html = "<table><thead><tr>";
      const header = tableRows[0] || [];
      header.forEach((c) => { html += `<th>${formatInlineMd(c)}</th>`; });
      html += "</tr></thead><tbody>";
      tableRows.slice(2).forEach((row) => {
        html += "<tr>" + row.map((c) => `<td>${formatInlineMd(c)}</td>`).join("") + "</tr>";
      });
      html += "</tbody></table>";
      out.push(html);
      inTable = false;
      tableRows = [];
    }

    for (let i = 0; i < lines.length; i++) {
      const line = lines[i];
      if (line.trim().startsWith("```")) {
        flushList();
        flushTable();
        if (!inCode) {
          inCode = true;
          codeBuf = [];
        } else {
          out.push(`<pre><code>${escHtml(codeBuf.join("\n"))}</code></pre>`);
          inCode = false;
        }
        continue;
      }
      if (inCode) {
        codeBuf.push(line);
        continue;
      }
      if (line.trim().startsWith("|") && line.trim().endsWith("|")) {
        flushList();
        inTable = true;
        const cells = line.trim().slice(1, -1).split("|").map((c) => c.trim());
        tableRows.push(cells);
        continue;
      } else {
        flushTable();
      }

      const hMatch = line.match(/^(#{1,3})\s+(.+)$/);
      if (hMatch) {
        flushList();
        const level = hMatch[1].length;
        const title = hMatch[2].trim();
        const slug = title.toLowerCase().replace(/[^a-z0-9\s-]/g, "").trim().replace(/\s+/g, "-");
        if (level <= 2) toc.push({ level, title, slug });
        out.push(`<h${level} id="${slug}">${formatInlineMd(title)}</h${level}>`);
        continue;
      }
      if (line.trim().startsWith("> ")) {
        flushList();
        out.push(`<blockquote>${formatInlineMd(line.trim().slice(2))}</blockquote>`);
        continue;
      }
      if (/^---+$/.test(line.trim())) {
        flushList();
        out.push("<hr />");
        continue;
      }
      const liMatch = line.match(/^\s*(?:[-*]|\d+\.)\s+(.+)$/);
      if (liMatch) {
        if (!inList) {
          out.push("<ul>");
          inList = true;
        }
        out.push(`<li>${formatInlineMd(liMatch[1])}</li>`);
        continue;
      }
      flushList();
      if (line.trim() === "") continue;
      out.push(`<p>${formatInlineMd(line)}</p>`);
    }
    flushList();
    flushTable();
    return { html: out.join("\n"), toc };
  }

  function getScopeState(scope) {
    if (!filtersByScope[scope]) {
      filtersByScope[scope] = { search: "", domain: "all", status: "all", section: "all", studyReveal: false };
    }
    if (!pageByScope[scope]) pageByScope[scope] = 1;
    return filtersByScope[scope];
  }

  function getStats() {
    const total = DATA.questions.length;
    let answered = 0;
    let correct = 0;
    DATA.questions.forEach((q) => {
      if (state.answers[q.id] !== undefined) {
        answered++;
        if (state.answers[q.id] === q.correct_index) correct++;
      }
    });
    return { total, answered, correct };
  }

  function renderTopBar() {
    const stats = getStats();
    const tabsHtml = [
      ...DATA.sections.map((sec, idx) => `
        <button class="tab-btn ${activeTab === sec.id ? "active" : ""}" data-tab="${sec.id}">
          <span class="tab-dot" style="background:${sec.color}"></span>
          0${idx + 1} · ${escHtml(sec.short_title)}
        </button>
      `),
      `<button class="tab-btn ${activeTab === "summary" ? "active" : ""}" data-tab="summary">
        <span class="tab-dot" style="background:#22d3ee"></span>
        Summary (README)
      </button>`,
      `<button class="tab-btn ${activeTab === "arena" ? "active" : ""}" data-tab="arena">
        <span class="tab-dot" style="background:#34d399"></span>
        250-Scenario Arena
      </button>`,
    ].join("");

    return `
      <header class="topbar">
        <div class="topbar-inner">
          <div class="brand">
            <div class="brand-logo">SA</div>
            <div>
              <div class="brand-title">Fullstack Solution Architect Academy</div>
              <div class="brand-sub">React.js · Python &amp; FastAPI · Aurora &amp; RDS · AWS Architecture · Databricks &amp; Storage</div>
            </div>
          </div>
          <div class="topbar-meta">
            <span class="pill pill-secure" title="Assets encrypted at rest & per-session via ${escHtml(CRYPTO_INFO.alg)}">
              🔒 Encrypted Vault (${escHtml(CRYPTO_INFO.alg)})
            </span>
            <span class="pill pill-progress">
              🎯 Score: ${stats.correct}/${stats.total} (${stats.answered} attempted)
            </span>
            <a class="btn btn-sm" href="/api/db/download" download="architect_rag_qa_db.json">⬇ JSON DB</a>
          </div>
        </div>
        <nav class="nav-tabs">${tabsHtml}</nav>
      </header>
    `;
  }

  function renderScenarioSection(scope, questionsPool, showSectionFilter) {
    const f = getScopeState(scope);
    const domains = Array.from(new Set(questionsPool.map((q) => q.domain_tag))).sort();

    const filtered = questionsPool.filter((q) => {
      if (showSectionFilter && f.section !== "all" && q.section !== f.section) return false;
      if (f.domain !== "all" && q.domain_tag !== f.domain) return false;
      if (f.status === "unanswered" && state.answers[q.id] !== undefined) return false;
      if (f.status === "bookmarked" && !state.bookmarks[q.id]) return false;
      if (f.status === "wrong" && (state.answers[q.id] === undefined || state.answers[q.id] === q.correct_index)) return false;
      if (f.search.trim()) {
        const needle = f.search.trim().toLowerCase();
        const hay = `${q.id} ${q.title} ${q.domain_tag} ${q.scenario} ${q.architect_answer}`.toLowerCase();
        if (!hay.includes(needle)) return false;
      }
      return true;
    });

    const perPage = 10;
    const totalPages = Math.max(1, Math.ceil(filtered.length / perPage));
    if (pageByScope[scope] > totalPages) pageByScope[scope] = totalPages;
    const curPage = pageByScope[scope];
    const pageItems = filtered.slice((curPage - 1) * perPage, curPage * perPage);

    const cardsHtml = pageItems.map((q) => {
      const chosen = state.answers[q.id];
      const isAnswered = chosen !== undefined;
      const isCorrect = isAnswered && chosen === q.correct_index;
      const isBookmarked = !!state.bookmarks[q.id];
      const reveal = isAnswered || f.studyReveal;
      const cardClass = isAnswered ? (isCorrect ? "q-card solved-correct" : "q-card solved-wrong") : "q-card";
      const letters = ["A", "B", "C", "D"];

      const optsHtml = q.options.map((opt, idx) => {
        let cls = "opt-btn";
        if (reveal) {
          if (idx === q.correct_index) cls += " opt-correct";
          else if (isAnswered && idx === chosen) cls += " opt-wrong";
        }
        return `
          <button class="${cls}" data-action="answer" data-qid="${q.id}" data-opt="${idx}">
            <span class="opt-letter">${letters[idx]}.</span>
            <span>${escHtml(opt)}</span>
          </button>
        `;
      }).join("");

      const analysisHtml = reveal ? `
        <div class="q-analysis">
          <h4>${isAnswered ? (isCorrect ? "✅ Principal Architect Match!" : "❌ Re-evaluate Architecture Trade-off") : "📘 Principal Architect Solution"}</h4>
          <div>${formatInlineMd(q.architect_answer)}</div>
          ${q.tradeoffs ? `<div class="q-subbox"><strong>Key Trade-off:</strong> ${formatInlineMd(q.tradeoffs)}</div>` : ""}
          ${q.followup_probe ? `<div class="q-subbox"><strong>Interviewer Follow-Up Probe:</strong> ${formatInlineMd(q.followup_probe)}</div>` : ""}
          <div style="margin-top:8px;">
            <button class="btn btn-sm" data-action="ask-bot-q" data-qid="${q.id}">🤖 Ask RAG Bot to Elaborate</button>
          </div>
        </div>
      ` : "";

      return `
        <div class="${cardClass}" id="card-${q.id}">
          <div class="q-meta">
            <div class="q-badges">
              <span class="q-id">${escHtml(q.id)}</span>
              <span class="q-tag">${escHtml(q.domain_tag)}</span>
              <span class="q-tag">${escHtml(q.difficulty || "Principal (20+ Yrs)")}</span>
            </div>
            <button class="btn btn-sm" data-action="bookmark" data-qid="${q.id}">
              ${isBookmarked ? "★ Bookmarked" : "☆ Bookmark"}
            </button>
          </div>
          <h3 class="q-title">${escHtml(q.title)}</h3>
          <p class="q-scenario">${escHtml(q.scenario)}</p>
          <div class="q-options">${optsHtml}</div>
          ${analysisHtml}
        </div>
      `;
    }).join("");

    const sectionSelect = showSectionFilter ? `
      <select class="select-box" data-filter="section" data-scope="${scope}">
        <option value="all" ${f.section === "all" ? "selected" : ""}>All 5 Sections (250)</option>
        ${DATA.sections.map((s) => `<option value="${s.id}" ${f.section === s.id ? "selected" : ""}>${escHtml(s.short_title)} (50)</option>`).join("")}
      </select>
    ` : "";

    return `
      <div class="section-block">
        <div class="section-header">
          <h2>🧠 20-Year Principal Architect Scenarios (${filtered.length} matching)</h2>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button class="btn btn-sm ${f.studyReveal ? "btn-primary" : ""}" data-action="toggle-reveal" data-scope="${scope}">
              ${f.studyReveal ? "👁 Study Reveal: ON" : "📝 Exam Mode (Click to Reveal)"}
            </button>
            <button class="btn btn-sm" data-action="reset-scope" data-scope="${scope}">↺ Reset Answers</button>
          </div>
        </div>

        <div class="scenario-toolbar">
          <input class="input-search" type="text" placeholder="Search scenarios, AWS services, failure modes…" value="${escHtml(f.search)}" data-filter="search" data-scope="${scope}" />
          ${sectionSelect}
          <select class="select-box" data-filter="domain" data-scope="${scope}">
            <option value="all" ${f.domain === "all" ? "selected" : ""}>All Domains</option>
            ${domains.map((d) => `<option value="${escHtml(d)}" ${f.domain === d ? "selected" : ""}>${escHtml(d)}</option>`).join("")}
          </select>
          <select class="select-box" data-filter="status" data-scope="${scope}">
            <option value="all" ${f.status === "all" ? "selected" : ""}>All Status</option>
            <option value="unanswered" ${f.status === "unanswered" ? "selected" : ""}>Unanswered</option>
            <option value="wrong" ${f.status === "wrong" ? "selected" : ""}>Needs Review (Wrong)</option>
            <option value="bookmarked" ${f.status === "bookmarked" ? "selected" : ""}>Bookmarked</option>
          </select>
        </div>

        <div class="scenario-list">
          ${cardsHtml || '<div class="card">No scenarios match your current filters.</div>'}
        </div>

        <div class="pagination-bar">
          <span style="font-size:0.84rem; color:var(--text-muted);">
            Page ${curPage} of ${totalPages} · Showing ${pageItems.length} of ${filtered.length} scenarios
          </span>
          <div style="display:flex; gap:8px;">
            <button class="btn btn-sm" data-action="page" data-scope="${scope}" data-page="${Math.max(1, curPage - 1)}" ${curPage <= 1 ? "disabled" : ""}>← Prev</button>
            <button class="btn btn-sm" data-action="page" data-scope="${scope}" data-page="${Math.min(totalPages, curPage + 1)}" ${curPage >= totalPages ? "disabled" : ""}>Next →</button>
          </div>
        </div>
      </div>
    `;
  }

  function renderModuleView(sec) {
    const allVideosCatalog = DATA.sections.flatMap((s) =>
      (s.videos || []).map((v, idx) => ({ ...v, _secId: s.id, _secShort: s.short_title, _idx: idx }))
    );
    const vidIdx = activeVideoBySection[sec.id] || 0;
    const moduleVid = sec.videos[vidIdx] || sec.videos[0];
    const activeVid = showAllVideos && allCourseVideoSelected
      ? (allVideosCatalog.find((v) => v.youtube_id === allCourseVideoSelected) || moduleVid)
      : moduleVid;
    const diagMode = activeDiagramBySection[sec.id] || "flowchart";
    const embedHost = videoPrivacyMode ? "https://www.youtube-nocookie.com" : "https://www.youtube.com";
    const embedSrc = `${embedHost}/embed/${activeVid.youtube_id}?rel=0&modestbranding=1&playsinline=1`;
    const isSpeaking = speakingVideoKey === `${activeVid._secId || sec.id}:${activeVid.youtube_id}`;

    const sectionQuestions = DATA.questions.filter((q) => q.section === sec.id);

    const diagramContent =
      diagMode === "flowchart"
        ? `<div><div style="font-size:0.86rem; color:var(--accent); font-weight:700; margin-bottom:10px;">${escHtml(sec.flowchart_title)}</div>${sec.flowchart_svg}</div>`
        : diagMode === "dfd"
        ? `<div><div style="font-size:0.86rem; color:var(--green); font-weight:700; margin-bottom:10px;">${escHtml(sec.dfd_title)}</div>${sec.dfd_svg}</div>`
        : `<div>
             <div style="font-size:0.86rem; color:var(--amber); font-weight:700; margin-bottom:10px;">High-Resolution Reference Architecture Plate (Click to Zoom)</div>
             <img src="${escHtml(sec.image)}" alt="${escHtml(sec.title)} Architecture Diagram" class="blueprint-img" data-action="zoom-img" />
           </div>`;

    return `
      <section class="module-hero" style="border-top: 3px solid ${sec.color};">
        <span class="module-badge" style="background:${sec.color}22; color:${sec.color}; border:1px solid ${sec.color}55;">
          ${escHtml(sec.badge)}
        </span>
        <h1>${escHtml(sec.title)}</h1>
        <p class="subtitle">${escHtml(sec.subtitle)}</p>

        <div class="primer-box">
          <strong style="color:var(--accent);">Fresh CS Graduate -> Architect Mental Model:</strong><br/>
          ${formatInlineMd(sec.fresh_grad_primer)}
        </div>

        <div class="roadmap-grid">
          ${sec.interview_roadmap.map((r) => `
            <div class="roadmap-card">
              <strong>${escHtml(r.level)}</strong>
              <p>${formatInlineMd(r.focus)}</p>
            </div>
          `).join("")}
        </div>
      </section>

      <section class="section-block">
        <div class="section-header">
          <h2>🎬 Official YouTube Videos &amp; Official Content Synopsis</h2>
          <div style="display:flex; gap:8px; flex-wrap:wrap;">
            <button class="btn btn-sm ${showAllVideos ? "btn-primary" : ""}" data-action="toggle-all-videos">
              ${showAllVideos ? "📚 All 12 Videos: ON" : "📚 All 12 Course Videos"}
            </button>
            <button class="btn btn-sm ${videoPrivacyMode ? "btn-primary" : ""}" data-action="toggle-video-privacy" title="Switch between youtube.com and youtube-nocookie.com embed hosts">
              ${videoPrivacyMode ? "🛡 Privacy Embed: ON" : "🌐 Standard Embed"}
            </button>
            <button class="btn btn-sm ${isSpeaking ? "btn-primary" : ""}" data-action="speak-synopsis" data-sec="${activeVid._secId || sec.id}" data-vid="${activeVid.youtube_id}">
              ${isSpeaking ? "⏹ Stop Audio Briefing" : "🔊 Audio Briefing"}
            </button>
            <a class="btn btn-sm" href="https://www.youtube.com/watch?v=${activeVid.youtube_id}" target="_blank" rel="noopener noreferrer">
              Watch on YouTube ↗
            </a>
          </div>
        </div>
        <div class="card">
          <div class="video-theater">
            <div>
              <div class="video-frame-wrap">
                <iframe
                  src="${embedSrc}"
                  title="${escHtml(activeVid.title)}"
                  referrerpolicy="strict-origin-when-cross-origin"
                  allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share"
                  allowfullscreen>
                </iframe>
              </div>
              <div class="video-playlist">
                ${showAllVideos
                  ? allVideosCatalog.map((v, i) => `
                      <button class="video-chip ${v.youtube_id === activeVid.youtube_id ? "active" : ""}" data-action="select-any-video" data-vid="${v.youtube_id}">
                        ▶ ${i + 1}. [${escHtml(v._secShort)}] ${escHtml(v.title.slice(0, 32))}${v.title.length > 32 ? "…" : ""}
                      </button>
                    `).join("")
                  : sec.videos.map((v, i) => `
                      <button class="video-chip ${i === vidIdx ? "active" : ""}" data-action="select-video" data-sec="${sec.id}" data-idx="${i}">
                        ▶ Video ${i + 1}: ${escHtml(v.title.slice(0, 44))}${v.title.length > 44 ? "…" : ""}
                      </button>
                    `).join("")
                }
              </div>
            </div>

            <div class="synopsis-panel">
              <div>
                <div class="synopsis-channel">Official Source: ${escHtml(activeVid.channel)} · ${escHtml(activeVid.duration)}</div>
                <h3>${escHtml(activeVid.title)}</h3>
                <p style="font-size:0.88rem; color:#cbd5e1; margin:8px 0 12px;">${formatInlineMd(activeVid.synopsis)}</p>
                <strong style="font-size:0.82rem; color:var(--accent);">Key Interview Takeaways:</strong>
                <ul class="takeaways-list">
                  ${activeVid.takeaways.map((t) => `<li>${formatInlineMd(t)}</li>`).join("")}
                </ul>
              </div>
              <div style="font-size:0.76rem; color:var(--text-muted); border-top:1px solid var(--border); padding-top:10px;">
                Served over HTTP (${escHtml(window.location.origin)}) with strict-origin referrer policy for smooth embed playback.
              </div>
            </div>
          </div>
        </div>
      </section>

      <section class="section-block">
        <div class="section-header">
          <h2>📐 Interactive Flowchart, DFD Diagram &amp; Architecture Blueprint</h2>
          <div class="diagram-tabs">
            <button class="btn btn-sm ${diagMode === "flowchart" ? "btn-primary" : ""}" data-action="select-diagram" data-sec="${sec.id}" data-mode="flowchart">Flowchart (SVG)</button>
            <button class="btn btn-sm ${diagMode === "dfd" ? "btn-primary" : ""}" data-action="select-diagram" data-sec="${sec.id}" data-mode="dfd">DFD Diagram (SVG)</button>
            <button class="btn btn-sm ${diagMode === "plate" ? "btn-primary" : ""}" data-action="select-diagram" data-sec="${sec.id}" data-mode="plate">Architecture Plate (PNG)</button>
          </div>
        </div>
        <div class="diagram-stage">${diagramContent}</div>
      </section>

      <section class="section-block">
        <div class="section-header">
          <h2>⚡ Complete Course Cheat Sheet &amp; Production Patterns</h2>
        </div>
        <div class="cheatsheet-grid">
          ${sec.cheat_sheet.map((cs) => `
            <div class="cs-card">
              <h3>${escHtml(cs.heading)}</h3>
              <p class="cs-summary">${formatInlineMd(cs.summary)}</p>
              <ul class="cs-points">
                ${cs.points.map((pt) => `<li>${formatInlineMd(pt)}</li>`).join("")}
              </ul>
              ${cs.code ? `<div class="code-block">${escHtml(cs.code)}</div>` : ""}
            </div>
          `).join("")}
        </div>
      </section>

      ${renderScenarioSection(sec.id, sectionQuestions, false)}
    `;
  }

  function renderSummaryTab() {
    const rendered = renderMarkdown(README_MD);
    return `
      <section class="module-hero" style="border-top:3px solid #22d3ee;">
        <span class="module-badge" style="background:rgba(34,211,238,0.16); color:#67e8f9; border:1px solid rgba(34,211,238,0.4);">
          Interview-Cracking Master Summary (README.md)
        </span>
        <h1>Principal Fullstack Solution Architect Playbook</h1>
        <p class="subtitle">
          Complete README.md interview summary decrypted in memory — designed so even reading this single tab prepares you to clear the interview.
        </p>
        <div style="display:flex; gap:10px; flex-wrap:wrap;">
          <a class="btn btn-primary btn-sm" href="/api/db/download" download="architect_rag_qa_db.json">⬇ Download Complete 250+ Q&amp;A JSON DB</a>
          <button class="btn btn-sm" data-action="jump-tab" data-tab="arena">🧠 Practice 250-Scenario Arena</button>
        </div>
      </section>

      <div class="readme-layout">
        <aside class="readme-toc">
          <h3>📑 Playbook Contents</h3>
          ${rendered.toc.map((item) => `
            <a class="toc-link" style="padding-left:${item.level === 2 ? 14 : 6}px" data-scroll="${item.slug}">
              ${escHtml(item.title)}
            </a>
          `).join("")}
        </aside>
        <article class="readme-body">${rendered.html}</article>
      </div>
    `;
  }

  function renderArenaTab() {
    const stats = getStats();
    return `
      <section class="module-hero" style="border-top:3px solid #34d399;">
        <span class="module-badge" style="background:rgba(52,211,153,0.16); color:#6ee7b7; border:1px solid rgba(52,211,153,0.4);">
          250 Principal Architect Scenarios · 50 Per Section
        </span>
        <h1>Cross-Domain 20-Year Solution Architect Interview Arena</h1>
        <p class="subtitle">
          Test yourself across React.js (50), Python &amp; FastAPI (50), Amazon Aurora &amp; RDS (50), AWS Solution Architecture (50), and Databricks &amp; Storage Integration (50).
        </p>
        <div style="display:flex; gap:10px; flex-wrap:wrap;">
          <span class="pill pill-progress">Attempted: ${stats.answered} / ${stats.total}</span>
          <span class="pill pill-secure">Accuracy: ${stats.answered ? Math.round((stats.correct / stats.answered) * 100) : 0}%</span>
        </div>
      </section>
      ${renderScenarioSection("arena", DATA.questions, true)}
    `;
  }

  function renderBotDock() {
    return `
      <div class="bot-dock" id="bot-dock">
        <div class="bot-panel" id="bot-panel">
          <div class="bot-header">
            <div>
              <div class="bot-header-title">🤖 Dynamic ML/RAG + Web Proxy Bot</div>
              <div class="bot-header-sub">JSON DB + Website RAG + Optional LLM + Invisible Web Proxy</div>
            </div>
            <div style="display:flex; gap:6px;">
              <button class="btn btn-sm" id="bot-settings-toggle" title="Optional LLM & Teach DB">⚙</button>
              <button class="btn btn-sm" id="bot-minimize" title="Minimize Bot">—</button>
            </div>
          </div>

          <div class="bot-toolbar">
            <label class="bot-toggle" title="Automatically invoke invisible server-side web proxy when JSON DB/RAG confidence is low">
              <input type="checkbox" id="bot-force-proxy" /> Force Web Proxy
            </label>
            <label class="bot-toggle" title="Save discovered proxy answers into data/qa_db.json automatically">
              <input type="checkbox" id="bot-auto-learn" checked /> Auto-Save to JSON DB
            </label>
            <a class="btn btn-sm" href="/api/db/download" download="architect_rag_qa_db.json">⬇ JSON DB</a>
          </div>

          <div class="bot-settings" id="bot-settings-drawer">
            <div style="display:flex; gap:6px;">
              <select id="bot-llm-provider" class="select-box" style="padding:4px 8px; font-size:0.75rem;">
                <option value="">Local ML/RAG Synthesizer (No Key Needed)</option>
                <option value="gemini">Gemini API Key</option>
                <option value="openai">OpenAI API Key</option>
              </select>
              <input id="bot-llm-key" type="password" placeholder="Optional API Key (session only)" class="input-search" style="padding:4px 8px; font-size:0.75rem;" />
            </div>
            <div style="border-top:1px solid var(--border); padding-top:6px; display:flex; flex-direction:column; gap:5px;">
              <strong style="color:var(--accent);">Teach / Add Custom Q&amp;A to JSON DB:</strong>
              <input id="teach-q" type="text" placeholder="Question / Prompt topic…" class="input-search" style="padding:5px 8px; font-size:0.75rem;" />
              <textarea id="teach-a" rows="2" placeholder="Architect answer to store in qa_db.json…" class="input-search" style="padding:5px 8px; font-size:0.75rem;"></textarea>
              <button class="btn btn-primary btn-sm" id="teach-save-btn">💾 Save to JSON DB</button>
            </div>
          </div>

          <div class="bot-messages" id="bot-messages"></div>

          <div class="bot-prompts">
            <button class="prompt-chip" data-prompt="Aurora I/O-Optimized vs Standard break-even?">Aurora I/O break-even?</button>
            <button class="prompt-chip" data-prompt="FastAPI async def vs def event loop blocking?">FastAPI event loop?</button>
            <button class="prompt-chip" data-prompt="React 19 RSC vs Client Components & hydration?">React 19 RSC?</button>
            <button class="prompt-chip" data-prompt="Databricks Auto Loader SQS & Unity Catalog KMS?">Databricks Unity + S3?</button>
            <button class="prompt-chip" data-prompt="AWS PrivateLink vs Transit Gateway overlapping CIDR?">PrivateLink vs TGW?</button>
          </div>

          <form class="bot-input-row" id="bot-form">
            <input id="bot-input" type="text" placeholder="Ask RAG DB or invisible web proxy…" autocomplete="off" />
            <button type="submit" class="btn btn-primary btn-sm">Send</button>
          </form>
        </div>

        <button class="bot-launcher" id="bot-launcher" title="Hover or Click to open Dynamic RAG & Web Proxy Bot">
          <span class="bot-pulse"></span>
          <span>Architect RAG + Proxy Bot</span>
        </button>
      </div>
    `;
  }

  function renderBotMessages() {
    const box = document.getElementById("bot-messages");
    if (!box) return;
    box.innerHTML = botMessages.map((m) => {
      if (m.role === "user") {
        return `<div class="bot-msg user">${escHtml(m.text)}</div>`;
      }
      const badgeCls = m.proxy_used ? "bot-mode-badge proxy" : "bot-mode-badge";
      const confPct = typeof m.confidence === "number" ? ` · ${Math.round(m.confidence * 100)}%` : "";
      const sourcesHtml = m.sources && m.sources.length
        ? `<div style="margin-top:8px; padding-top:6px; border-top:1px dashed rgba(148,163,184,0.25); font-size:0.72rem; color:#94a3b8;">
            Sources: ${m.sources.slice(0, 3).map((s) =>
              s.url
                ? `<a href="${escHtml(s.url)}" target="_blank" rel="noopener noreferrer">${escHtml(s.title)}</a>`
                : `<span>${escHtml(s.id)} (${escHtml(s.source)})</span>`
            ).join(" · ")}
           </div>`
        : "";
      return `
        <div class="bot-msg assistant">
          <div class="bot-badge-row">
            <span class="${badgeCls}">${escHtml(m.mode || "RAG")}${confPct}</span>
          </div>
          <div>${renderMarkdown(m.text).html}</div>
          ${sourcesHtml}
        </div>
      `;
    }).join("");
    box.scrollTop = box.scrollHeight;
  }

  async function sendBotQuery(queryText) {
    const q = (queryText || "").trim();
    if (!q) return;
    botMessages.push({ role: "user", text: q });
    botMessages.push({ role: "assistant", mode: "Searching RAG & Proxy…", text: "Analyzing JSON DB, Website RAG & Web Proxy…" });
    renderBotMessages();

    const forceProxy = !!document.getElementById("bot-force-proxy")?.checked;
    const autoLearn = !!document.getElementById("bot-auto-learn")?.checked;
    const provider = document.getElementById("bot-llm-provider")?.value || null;
    const apiKey = document.getElementById("bot-llm-key")?.value?.trim() || null;

    try {
      const resp = await fetch("/api/bot/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: q,
          section: "all",
          force_web_proxy: forceProxy,
          auto_learn: autoLearn,
          provider,
          api_key: apiKey,
        }),
      });
      const data = await resp.json();
      botMessages.pop();
      botMessages.push({
        role: "assistant",
        mode: data.mode || "RAG",
        confidence: data.confidence,
        proxy_used: !!data.proxy_used,
        text: data.answer || "No answer returned.",
        sources: data.sources || [],
      });
    } catch (err) {
      botMessages.pop();
      botMessages.push({
        role: "assistant",
        mode: "Error",
        text: "Failed to reach RAG backend: " + (err && err.message ? err.message : String(err)),
      });
    }
    renderBotMessages();
  }

  function renderApp() {
    const root = document.getElementById("app");
    const activeSec = DATA.sections.find((s) => s.id === activeTab);
    let mainHtml = "";
    if (activeTab === "summary") mainHtml = renderSummaryTab();
    else if (activeTab === "arena") mainHtml = renderArenaTab();
    else if (activeSec) mainHtml = renderModuleView(activeSec);

    root.innerHTML = `
      <div class="app-shell">
        ${renderTopBar()}
        <div class="main-scroll" id="main-scroll">
          <main class="container">${mainHtml}</main>
        </div>
      </div>
      ${renderBotDock()}
      <div class="modal-backdrop" id="img-modal">
        <div class="modal-content">
          <button class="btn btn-sm" id="modal-close" style="position:absolute; top:10px; right:10px;">✕ Close</button>
          <img id="modal-img" src="" alt="Diagram Preview" />
        </div>
      </div>
    `;
    bindEvents();
    renderBotMessages();
  }

  function openBot(pin) {
    const dock = document.getElementById("bot-dock");
    if (dock) dock.classList.add("open");
    if (pin) botPinned = true;
  }

  function closeBot() {
    botPinned = false;
    const dock = document.getElementById("bot-dock");
    if (dock) dock.classList.remove("open");
  }

  function bindEvents() {
    document.querySelectorAll("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTab = btn.getAttribute("data-tab");
        saveProgress();
        renderApp();
        const scroller = document.getElementById("main-scroll");
        if (scroller) scroller.scrollTo({ top: 0, behavior: "smooth" });
      });
    });

    document.querySelectorAll("[data-action='jump-tab']").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeTab = btn.getAttribute("data-tab");
        saveProgress();
        renderApp();
      });
    });

    document.querySelectorAll("[data-scroll]").forEach((link) => {
      link.addEventListener("click", (e) => {
        e.preventDefault();
        const target = document.getElementById(link.getAttribute("data-scroll"));
        if (target) target.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });

    document.querySelectorAll("[data-action='select-video']").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (window.speechSynthesis) window.speechSynthesis.cancel();
        speakingVideoKey = null;
        showAllVideos = false;
        activeVideoBySection[btn.getAttribute("data-sec")] = Number(btn.getAttribute("data-idx"));
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='toggle-all-videos']").forEach((btn) => {
      btn.addEventListener("click", () => {
        showAllVideos = !showAllVideos;
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='select-any-video']").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (window.speechSynthesis) window.speechSynthesis.cancel();
        speakingVideoKey = null;
        allCourseVideoSelected = btn.getAttribute("data-vid");
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='toggle-video-privacy']").forEach((btn) => {
      btn.addEventListener("click", () => {
        videoPrivacyMode = !videoPrivacyMode;
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='speak-synopsis']").forEach((btn) => {
      btn.addEventListener("click", () => {
        const secId = btn.getAttribute("data-sec");
        const vidId = btn.getAttribute("data-vid");
        const key = `${secId}:${vidId}`;
        if (!window.speechSynthesis) return;
        if (speakingVideoKey === key) {
          window.speechSynthesis.cancel();
          speakingVideoKey = null;
          renderApp();
          return;
        }
        const secObj = DATA.sections.find((s) => s.id === secId);
        const vidObj = secObj && secObj.videos.find((v) => v.youtube_id === vidId);
        if (!vidObj) return;
        window.speechSynthesis.cancel();
        const text = `${vidObj.title}. Official source: ${vidObj.channel}. ${vidObj.synopsis} Key takeaways: ${vidObj.takeaways.join(". ")}`;
        const utter = new SpeechSynthesisUtterance(text);
        utter.rate = 1.02;
        utter.onend = () => { speakingVideoKey = null; renderApp(); };
        speakingVideoKey = key;
        window.speechSynthesis.speak(utter);
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='select-diagram']").forEach((btn) => {
      btn.addEventListener("click", () => {
        activeDiagramBySection[btn.getAttribute("data-sec")] = btn.getAttribute("data-mode");
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='zoom-img']").forEach((img) => {
      img.addEventListener("click", () => {
        document.getElementById("modal-img").src = img.src;
        document.getElementById("img-modal").classList.add("open");
      });
    });

    const modal = document.getElementById("img-modal");
    const modalClose = document.getElementById("modal-close");
    if (modal && modalClose) {
      modalClose.addEventListener("click", () => modal.classList.remove("open"));
      modal.addEventListener("click", (e) => { if (e.target === modal) modal.classList.remove("open"); });
    }

    document.querySelectorAll("[data-action='answer']").forEach((btn) => {
      btn.addEventListener("click", () => {
        const qid = btn.getAttribute("data-qid");
        const opt = Number(btn.getAttribute("data-opt"));
        state.answers[qid] = opt;
        saveProgress();
        renderApp();
        const card = document.getElementById("card-" + qid);
        if (card) card.scrollIntoView({ block: "nearest" });
      });
    });

    document.querySelectorAll("[data-action='bookmark']").forEach((btn) => {
      btn.addEventListener("click", () => {
        const qid = btn.getAttribute("data-qid");
        state.bookmarks[qid] = !state.bookmarks[qid];
        saveProgress();
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='ask-bot-q']").forEach((btn) => {
      btn.addEventListener("click", () => {
        const qid = btn.getAttribute("data-qid");
        const qObj = DATA.questions.find((x) => x.id === qid);
        if (qObj) {
          openBot(true);
          sendBotQuery(`Deep dive on ${qObj.title}: ${qObj.scenario.slice(0, 180)}`);
        }
      });
    });

    document.querySelectorAll("[data-action='toggle-reveal']").forEach((btn) => {
      btn.addEventListener("click", () => {
        const f = getScopeState(btn.getAttribute("data-scope"));
        f.studyReveal = !f.studyReveal;
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='reset-scope']").forEach((btn) => {
      btn.addEventListener("click", () => {
        const scope = btn.getAttribute("data-scope");
        DATA.questions.forEach((q) => {
          if (scope === "arena" || q.section === scope) delete state.answers[q.id];
        });
        saveProgress();
        renderApp();
      });
    });

    document.querySelectorAll("[data-action='page']").forEach((btn) => {
      btn.addEventListener("click", () => {
        const scope = btn.getAttribute("data-scope");
        pageByScope[scope] = Number(btn.getAttribute("data-page"));
        renderApp();
      });
    });

    document.querySelectorAll("[data-filter]").forEach((el) => {
      const evt = el.tagName === "INPUT" ? "input" : "change";
      el.addEventListener(evt, () => {
        const scope = el.getAttribute("data-scope");
        const key = el.getAttribute("data-filter");
        const f = getScopeState(scope);
        f[key] = el.value;
        pageByScope[scope] = 1;
        renderApp();
        const restored = document.querySelector(`[data-filter="${key}"][data-scope="${scope}"]`);
        if (restored && el.tagName === "INPUT") {
          restored.focus();
          restored.setSelectionRange(restored.value.length, restored.value.length);
        }
      });
    });

    // Bottom-right Bot: Minimized on load, opens on Hover OR Click
    const dock = document.getElementById("bot-dock");
    const launcher = document.getElementById("bot-launcher");
    const minimizeBtn = document.getElementById("bot-minimize");
    const settingsBtn = document.getElementById("bot-settings-toggle");
    const settingsDrawer = document.getElementById("bot-settings-drawer");
    const botForm = document.getElementById("bot-form");
    const teachBtn = document.getElementById("teach-save-btn");

    if (launcher && dock) {
      launcher.addEventListener("mouseenter", () => {
        clearTimeout(botHoverTimer);
        botHoverTimer = setTimeout(() => openBot(false), 120);
      });
      dock.addEventListener("mouseleave", () => {
        clearTimeout(botHoverTimer);
        if (!botPinned) {
          botHoverTimer = setTimeout(() => {
            if (!botPinned) dock.classList.remove("open");
          }, 280);
        }
      });
      launcher.addEventListener("click", () => {
        if (dock.classList.contains("open") && botPinned) closeBot();
        else openBot(true);
      });
    }

    if (minimizeBtn) minimizeBtn.addEventListener("click", closeBot);
    if (settingsBtn && settingsDrawer) {
      settingsBtn.addEventListener("click", () => settingsDrawer.classList.toggle("visible"));
    }

    document.querySelectorAll(".prompt-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        openBot(true);
        sendBotQuery(chip.getAttribute("data-prompt"));
      });
    });

    if (botForm) {
      botForm.addEventListener("submit", (e) => {
        e.preventDefault();
        openBot(true);
        const inp = document.getElementById("bot-input");
        const val = inp.value;
        inp.value = "";
        sendBotQuery(val);
      });
    }

    if (teachBtn) {
      teachBtn.addEventListener("click", async () => {
        const q = document.getElementById("teach-q").value.trim();
        const a = document.getElementById("teach-a").value.trim();
        if (!q || !a) return;
        const r = await fetch("/api/db/learn", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: q, answer: a, section: "general" }),
        });
        if (r.ok) {
          const res = await r.json();
          document.getElementById("teach-q").value = "";
          document.getElementById("teach-a").value = "";
          botMessages.push({
            role: "assistant",
            mode: "JSON DB Updated",
            text: `Saved **${res.entry.id}** into \`data/qa_db.json\` (Total RAG docs: ${res.db_total}).`,
          });
          renderBotMessages();
        }
      });
    }
  }

  renderApp();
})();
