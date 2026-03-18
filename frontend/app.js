let lastUserId = null;
let lastSessionId = null;
let timerId = null;
let timerStart = null;

function el(id) { return document.getElementById(id); }

function setStatus(msg) { el("status").textContent = msg; }

function setLoading(isLoading, msg) {
  const status = el("status");
  if (isLoading) {
    // If we already have the spinner wrapper, just update the text for smoother UI.
    if (!status.querySelector(".spinner")) {
      status.innerHTML = `<span class="spinner" aria-hidden="true"></span><span id="statusText">${msg || "Loading..."}</span>`;
    } else {
      const textSpan = status.querySelector("#statusText");
      if (textSpan) textSpan.textContent = msg || "Loading...";
    }
  } else {
    status.textContent = msg || "";
  }
}

function startTimer(prefix) {
  const label = prefix || "Working";
  if (timerId) clearInterval(timerId);
  timerStart = Date.now();
  setLoading(true, `${label} (0m 0s)`);
  timerId = setInterval(() => {
    if (!timerStart) return;
    const elapsedMs = Date.now() - timerStart;
    let secs = Math.floor(elapsedMs / 1000);
    const mins = Math.floor(secs / 60);
    secs = secs % 60;
    setLoading(true, `${label} (${mins}m ${secs}s)`);
  }, 500);
}

function stopTimer(finalMessage) {
  if (timerId) {
    clearInterval(timerId);
    timerId = null;
  }
  timerStart = null;
  if (finalMessage) {
    setLoading(false, finalMessage);
  } else {
    setLoading(false, "");
  }
}

function renderSkeleton() {
  const root = el("results");
  root.innerHTML = `
    <div class="skeleton">
      <div class="s-line w-60"></div>
      <div class="s-line w-40"></div>
      <div class="s-line w-90"></div>
    </div>
    <div class="skeleton">
      <div class="s-line w-60"></div>
      <div class="s-line w-40"></div>
      <div class="s-line w-90"></div>
    </div>
    <div class="skeleton">
      <div class="s-line w-60"></div>
      <div class="s-line w-40"></div>
      <div class="s-line w-90"></div>
    </div>
  `;
}

function renderResults(phase1) {
  const root = el("results");
  root.innerHTML = "";

  const ranked = phase1?.ranking?.ranked_papers || [];
  if (!ranked.length) {
    root.textContent = "No results yet.";
    return;
  }

  const top = ranked.slice(0, 20);
  for (const r of top) {
    const d = r.paper_data || {};
    const div = document.createElement("div");
    div.className = "paper";
    const pid = d.display_id || r.paper_id || d.id || "";
    const src = d.source || "";
    const url =
      d.source_url ||
      d.pdf_url ||
      (d.doi ? `https://doi.org/${d.doi}` : "") ||
      (d.metadata && (d.metadata.url || d.metadata.arxiv_url)) ||
      "";
    const idLine = pid ? `<div class="meta">identifier: <code>${pid}</code></div>` : "";
    const srcLine = src ? `<span class="pill">${src}</span>` : "";
    const linkLine = url
      ? `<div class="meta"><a href="${url}" target="_blank" rel="noopener noreferrer">Open source</a></div>`
      : "";
    div.innerHTML = `
      <div><strong>${(r.title || d.title || "").replaceAll("<","&lt;")}</strong></div>
      <div class="meta">
        <span class="pill">score ${(r.score ?? 0).toFixed(3)}</span>${srcLine ? " " + srcLine : ""}
        <span class="pill">${d.year ?? "year?"}</span>
        <span class="pill">${(d.venue ?? "venue?").replaceAll("<","&lt;")}</span>
      </div>
      ${idLine}
      <div class="meta">${(d.abstract || "").slice(0, 240).replaceAll("<","&lt;")}</div>
      ${linkLine}
    `;
    root.appendChild(div);
  }
  // Reveal the selection section now that we have some results
  const sel = el("selectionCard");
  if (sel) sel.classList.remove("hidden");
}

function renderAnalysis(payload) {
  const root = el("analysis");
  root.innerHTML = "";
  if (!payload) {
    root.textContent = "No analysis data.";
    return;
  }
  const results = payload.results || [];
  if (!results.length) {
    root.textContent = payload.warning || "No analysis results.";
    return;
  }

  results.forEach((item, idx) => {
    const a = item.analysis || {};
    const exec = a.analysis?.executive_summary || "No executive summary available.";
    const meta = a.analysis_metadata || {};
    const limit = (a.analysis?.technical_analysis?.limitations || []).slice(0, 3);

    const card = document.createElement("div");
    card.className = "analysis-card";
    card.innerHTML = `
      <div class="analysis-meta">
        <span class="badge">Paper ${idx + 1}</span>
        ${a.paper_id ? `<span>id: <code>${a.paper_id}</code></span>` : ""}
      </div>
      <h3>Executive summary</h3>
      <p>${exec}</p>
      ${
        limit.length
          ? `<h4>Key limitations</h4><ul>${limit
              .map((l) => `<li>${l}</li>`)
              .join("")}</ul>`
          : ""
      }
    `;
    root.appendChild(card);
  });
}

async function doSearch() {
  const q = el("query").value.trim();
  if (!q) return;
  startTimer("Searching…");
  renderSkeleton();
  el("searchBtn").disabled = true;
  try {
    const resp = await fetch("/api/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_query: q, session_id: lastSessionId })
    });
    const raw = await resp.text();
    let data = null;
    try { data = JSON.parse(raw); } catch (_) { /* non-JSON error */ }
    if (!resp.ok) throw new Error(data?.detail || "Search failed");
    lastUserId = data.user_id;
    lastSessionId = data.session_id;
    renderResults(data.phase1);
    stopTimer(`Done. session_id=${lastSessionId}`);
  } catch (e) {
    console.error(e);
    el("results").textContent = "No results (request failed). Check the status message for details.";
    stopTimer(String(e.message || e));
  } finally {
    el("searchBtn").disabled = false;
  }
}

async function doAnalyze() {
  const ids = el("selectedIds").value.split("\n").map(s => s.trim()).filter(Boolean);
  if (!lastUserId || !lastSessionId) {
    stopTimer("Run a search first to create a user/session.");
    return;
  }
  if (!ids.length) {
    stopTimer("Paste at least one paper UUID to analyze.");
    return;
  }
  startTimer("Analyzing…");
  el("analyzeBtn").disabled = true;
  try {
    const resp = await fetch("/api/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_id: lastUserId, session_id: lastSessionId, paper_ids: ids })
    });
    const raw = await resp.text();
    let data = null;
    try { data = JSON.parse(raw); } catch (_) { /* non-JSON error */ }
    if (!resp.ok) throw new Error(data?.detail || "Analyze failed");
    renderAnalysis(data);
    stopTimer("Analysis complete.");
  } catch (e) {
    console.error(e);
    stopTimer(String(e.message || e));
  } finally {
    el("analyzeBtn").disabled = false;
  }
}

el("searchBtn").addEventListener("click", doSearch);
el("analyzeBtn").addEventListener("click", doAnalyze);

