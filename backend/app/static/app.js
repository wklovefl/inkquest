const $ = (sel) => document.querySelector(sel);
const S = {
  books: [], health: null, session: null, character: null, review: null, briefing: null,
  bookId: null, busy: false, poll: null, artBook: null, artInfo: null,
  stageView: { scale: 1, tx: 0, ty: 0, worldW: 0, vw: 0, vh: 0, actKey: "" },
  graphShowAll: false, charFilter: "",
};

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(path, opts = {}) {
  const res = await fetch(path, { headers: { "Content-Type": "application/json" }, ...opts });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data?.error?.message || `${res.status} ${res.statusText}`);
  return data;
}

let toastTimer = null;
function toast(msg) {
  const el = $("#toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
}

function show(view) {
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("active"));
  $(`#view${view}`).classList.add("active");
  window.scrollTo({ top: 0, behavior: "instant" });
}

async function loadHealth() {
  try {
    const h = await api("/api/health");
    S.health = h;
    $("#enginePill").textContent = `${h.provider} · ${h.npc_model}`;
    $("#statEngine").textContent = h.provider;
    $("#statBooks").textContent = h.books;
  } catch (err) {
    $("#enginePill").textContent = "离线";
    console.error(err);
  }
}

async function loadBooks() {
  S.books = await api("/api/books");
  $("#statBooks").textContent = S.books.length;
  const grid = $("#bookGrid");
  if (!S.books.length) {
    grid.innerHTML = `<p class="muted">书架还是空的——右上角粘贴一段推理小说试试。</p>`;
    return;
  }
  grid.innerHTML = S.books.map((b) => `
    <article class="book">
      <span class="badge ${b.status === "COMPILING" ? "compiling" : ""}">
        ${b.is_seed ? "预置世界" : b.status === "COMPILING" ? "编译中" : "已编译"}
      </span>
      <div class="book-cover"><b>${esc(b.title)}</b></div>
      <div class="book-body">
        <div class="meta">
          <span>${b.acts} 幕</span><span>${b.characters} 角色</span><span>${b.clues} 线索</span>
          <span>${b.profile}</span>
        </div>
        <div class="summary">${esc(b.summary || "等待编译…")}</div>
        <div class="book-foot">
          <button class="primary" data-play="${b.id}" ${b.status !== "READY" ? "disabled" : ""}>进入</button>
          <button class="ghost" data-review="${b.id}" ${b.status !== "READY" ? "disabled" : ""}>校对</button>
          <button class="ghost" data-art="${b.id}" ${b.status !== "READY" ? "disabled" : ""}>导入立绘</button>
          ${b.is_seed ? "" : `<button class="ghost" data-recompile="${b.id}">重编译</button>`}
          ${b.is_seed ? "" : `<button class="ghost" data-cleanup="${b.id}">清洗人物</button>`}
          <button class="ghost" data-del="${b.id}">删除</button>
        </div>
      </div>
    </article>`).join("");

  grid.querySelectorAll("[data-play]").forEach((btn) => btn.addEventListener("click", () => startGame(+btn.dataset.play)));
  grid.querySelectorAll("[data-review]").forEach((btn) =>
    btn.addEventListener("click", () => openReview(+btn.dataset.review)));
  grid.querySelectorAll("[data-art]").forEach((btn) =>
    btn.addEventListener("click", () => openArtModal(+btn.dataset.art)));
  grid.querySelectorAll("[data-recompile]").forEach((btn) => btn.addEventListener("click", async () => {
    if (!confirm("用当前模型和最新人物清洗规则重新编译这本书？")) return;
    const id = btn.dataset.recompile;
    btn.disabled = true;
    btn.textContent = "重编译…";
    try {
      const info = await api(`/api/books/${id}/recompile`, { method: "POST" });
      setJobUI({ step: "重新编译排队中", progress: 0, log: [] });
      const job = await pollJob(info.job_id);
      toast(job.status === "done" ? "重新编译完成" : `重新编译失败：${job.message || ""}`);
      await loadBooks();
    } catch (err) {
      toast(String(err.message || err));
    } finally {
      btn.disabled = false;
      btn.textContent = "重编译";
    }
  }));
  grid.querySelectorAll("[data-cleanup]").forEach((btn) => btn.addEventListener("click", async () => {
    btn.disabled = true;
    btn.textContent = "清洗中…";
    try {
      const res = await api(`/api/books/${btn.dataset.cleanup}/cleanup`, { method: "POST" });
      if (!res.changed) {
        toast("没有可清洗的人物数据");
      } else {
        const det = res.detective ? ` · 侦探=${res.detective}` : "";
        toast(`人物清洗完成：${res.before} → ${res.after} 位角色${det}`);
      }
      await loadBooks();
    } catch (err) {
      toast(String(err.message || err));
    } finally {
      btn.disabled = false;
      btn.textContent = "清洗人物";
    }
  }));
  grid.querySelectorAll("[data-del]").forEach((btn) => btn.addEventListener("click", async () => {
    if (!confirm("删除这本书及其编译结果？")) return;
    await api(`/api/books/${btn.dataset.del}`, { method: "DELETE" });
    await loadBooks();
  }));
}

/* ---------------- import ---------------- */

async function uploadBookFile(file) {
  const fd = new FormData();
  fd.append("file", file, file.name);
  fd.append("title", $("#impTitle").value.trim());
  fd.append("author", "");
  fd.append("profile", $("#impProfile").value || "");
  const btn = $("#btnImport");
  btn.disabled = true;
  btn.textContent = "解析中…";
  setJobUI({ step: "解析 MOBI…", progress: 0, log: [] });
  try {
    const res = await fetch("/api/books/upload", { method: "POST", body: fd });
    const info = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(info?.error?.message || `${res.status} ${res.statusText}`);
    if (info.cached) {
      toast("命中编译缓存，秒级加载完成");
    } else {
      const job = await pollJob(info.job_id);
      toast(job.status === "done" ? "编译完成，进入书架" : `编译失败：${job.message || ""}`);
    }
    $("#impText").value = "";
    await loadBooks();
    await loadHealth();
  } catch (err) {
    toast(String(err.message || err));
  } finally {
    btn.disabled = false;
    btn.textContent = "开始编译";
  }
}

$("#impFile").addEventListener("change", async (e) => {
  const file = e.target.files?.[0];
  if (!file) return;
  if (file.name.toLowerCase().endsWith(".mobi")) {
    toast(`正在解析 MOBI：${file.name}`);
    await uploadBookFile(file);
    e.target.value = "";
    return;
  }
  const text = await file.text();
  $("#impText").value = text;
  if (!$("#impTitle").value) $("#impTitle").value = file.name.replace(/\.[^.]+$/, "");
  toast(`已读取 ${file.name}（${text.length} 字）`);
});

function setJobUI(job) {
  $("#jobBox").classList.remove("hidden");
  $("#jobStep").textContent = job.step || job.status;
  $("#jobPct").textContent = `${job.progress || 0}%`;
  $("#jobBar").style.width = `${job.progress || 0}%`;
  const lines = (job.log || []).slice(-8).map((l) => `[${l.p}%] ${l.s} ${l.m || ""}`);
  $("#jobLog").textContent = lines.join("\n");
}

async function pollJob(jobId) {
  clearInterval(S.poll);
  return new Promise((resolve) => {
    S.poll = setInterval(async () => {
      try {
        const job = await api(`/api/jobs/${jobId}`);
        setJobUI(job);
        if (job.status === "done" || job.status === "failed") {
          clearInterval(S.poll);
          resolve(job);
        }
      } catch (err) {
        clearInterval(S.poll);
        resolve({ status: "failed", message: String(err) });
      }
    }, 700);
  });
}

/* ---------------- game ---------------- */

const TIME_LABELS = { dusk: "黄昏", night: "午夜", dawn: "黎明", day: "白天", rain: "雨夜" };

async function startGame(bookId) {
  try {
    S.bookId = bookId;
    S.briefing = await api(`/api/books/${bookId}/briefing`);
    renderBriefing();
    show("Briefing");
  } catch (err) {
    toast(String(err.message || err));
  }
}

function renderBriefing() {
  const b = S.briefing;
  $("#briefingTitle").textContent = b.title;
  $("#briefingSub").textContent = `${b.author || "佚名"} · ${b.profile} · 共 ${b.act_count} 幕`;
  $("#briefTime").textContent = b.time || "未知时间";
  $("#briefPlace").textContent = b.place || "案发现场";
  $("#briefRole").textContent = b.your_role || "调查者";
  $("#briefYou").textContent = b.you_are || "";
  $("#briefBackground").textContent = b.background || "";
  $("#briefIncident").textContent = b.incident || "";
  $("#briefObjective").textContent = b.objective ? `调查目标：${b.objective}` : "";
  $("#playerPortrait").src = `${b.player_portrait_url}?view=card`;
  $("#briefCompanions").innerHTML = (b.companions || []).map((c) => `
    <div class="companion">
      <img src="${esc(c.portrait_url)}" alt="${esc(c.name)}" loading="lazy" />
      <div><b>${esc(c.name)}</b><span>${esc(c.role || "随行")}</span><span>${esc(c.note || "")}</span></div>
    </div>`).join("");
  $("#briefingSuspects").innerHTML = (b.suspects || []).map((x) => `
    <article class="suspect">
      <img src="${esc(x.portrait_url)}?view=card" alt="${esc(x.name)}" loading="lazy" />
      <div class="suspect-meta">
        <b>${esc(x.name)}</b>
        <span>${esc(x.role || "当事人")}</span>
        <span>${esc(x.appearance || "原著未详述外貌")}</span>
      </div>
    </article>`).join("");
}

async function enterGame() {
  if (!S.bookId) return;
  try {
    const state = await api("/api/sessions", { method: "POST", body: JSON.stringify({ book_id: S.bookId }) });
    S.session = state;
    S.character = null;
    S.charFilter = "";
    S.graphShowAll = false;
    S.stageView = { scale: 1, tx: 0, ty: 0, worldW: 0, vw: 0, vh: 0, actKey: "" };
    const filter = $("#charFilter");
    if (filter) filter.value = "";
    $("#messages").innerHTML = "";
    $("#traceBox").innerHTML = "";
    show("Game");
    renderGame();
    addMsg("system", `${state.title} · ${state.act_title}：${state.act_goal || "调查开始"}`);
  } catch (err) {
    toast(String(err.message || err));
  }
}

function updateScene() {
  const st = S.session;
  if (!st) return;
  const bg = $("#stageBg");
  const url = `${st.scene_url}?v=${st.act_idx}`;
  bg.style.opacity = "0";
  const preload = new Image();
  const reveal = () => { bg.style.backgroundImage = `url("${url}")`; bg.style.opacity = "1"; };
  preload.onload = reveal;
  preload.onerror = reveal;
  preload.src = url;
  $("#sceneTitle").textContent = st.act_title || "案发现场";
  $("#sceneTime").textContent = TIME_LABELS[st.time_of_day] || "";
}

function renderGame() {
  const st = S.session;
  if (!st) return;
  $("#actTitle").textContent = st.act_title;
  $("#actGoal").textContent = st.act_goal || "";
  $("#actTrack").innerHTML = Array.from({ length: st.act_count }, (_, i) => {
    const cls = i + 1 < st.act_idx ? "done" : i + 1 === st.act_idx ? "current" : "";
    return `<span class="act-dot ${cls}" title="第 ${i + 1} 幕"></span>`;
  }).join("");
  updateScene();
  $("#evCount").textContent = st.evidence.length;
  renderChars();
  renderEvidence();
  renderGraph(st);
  renderStage();
  renderActProgress();
  if (S.character) selectCharacter(S.character);
  else toggleDock(false);
}

function toggleDock(open) {
  $("#chatDock").classList.toggle("open", !!open);
  $("#stageHint").classList.toggle("hidden", !!open);
}

function renderChars() {
  const st = S.session;
  const q = (S.charFilter || "").trim().toLowerCase();
  const people = (st.characters || []).filter((c) =>
    !q || (c.name || "").toLowerCase().includes(q) || (c.role || "").toLowerCase().includes(q));
  if (!people.length) {
    $("#charList").innerHTML = `<div class="muted small">没有匹配「${esc(S.charFilter)}」的人物</div>`;
    return;
  }
  $("#charList").innerHTML = people.map((c) => `
    <div class="char" data-char="${esc(c.name)}">
      <div class="char-top">
        <img class="avatar-img" src="${esc(c.portrait_url || "")}?view=head" alt="${esc(c.name)}" loading="lazy" />
        <div>
          <div class="char-name">${esc(c.name)}</div>
          <div class="char-role">${esc(c.role || "当事人")}</div>
        </div>
        <span class="mood">${esc(c.mood)}</span>
      </div>
      <div class="meters-sm">
        <span>信任</span><span class="bar trust"><i style="width:${c.trust}%"></i></span>
        <span>慌张</span><span class="bar panic"><i style="width:${c.panic}%"></i></span>
      </div>
    </div>`).join("");
  document.querySelectorAll("[data-char]").forEach((el) =>
    el.addEventListener("click", () => selectCharacter(el.dataset.char)));
}

function renderEvidence() {
  const st = S.session;
  const bag = $("#evidenceBag");
  if (!st.evidence.length) {
    bag.innerHTML = `<span class="muted small">还没有物证。试试「搜索现场」或让 NPC 提到它。</span>`;
    return;
  }
  bag.innerHTML = st.evidence.map((c) =>
    `<span class="ev" data-ev="${esc(c.code)}" title="${esc(c.description)}">${esc(c.name)}</span>`).join("");
  bag.querySelectorAll("[data-ev]").forEach((el) =>
    el.addEventListener("click", () => presentEvidence(el.dataset.ev)));
}

function selectCharacter(name) {
  const st = S.session;
  if (!st || !name) { S.character = null; toggleDock(false); return; }
  S.character = name;
  const c = st.characters.find((x) => x.name === name);
  document.querySelectorAll("[data-char]").forEach((el) =>
    el.classList.toggle("active", el.dataset.char === name));
  document.querySelectorAll("[data-fig]").forEach((el) =>
    el.classList.toggle("focused", el.dataset.fig === name));
  $("#stagePeople").classList.toggle("has-focus", true);
  toggleDock(true);
  if (!c) return;
  $("#chatName").textContent = name;
  const avatar = $("#chatAvatar");
  avatar.textContent = name.slice(0, 1);
  avatar.style.color = "";
  avatar.style.backgroundImage = "";
  if (c.portrait_url) {
    avatar.style.backgroundImage = `url("${c.portrait_url}?view=head")`;
    avatar.style.backgroundSize = "cover";
    avatar.style.backgroundPosition = "center";
    avatar.style.color = "transparent";
  }
  $("#chatMood").textContent = `${c.role || "当事人"} · 情绪：${c.mood || "平静"}`;
  $("#mTrust").textContent = c.trust ?? 0;
  $("#mPanic").textContent = c.panic ?? 0;
  renderSuggestions();
  const card = document.querySelector(`[data-char="${CSS.escape(name)}"]`);
  if (card) card.scrollIntoView({ block: "nearest" });
  if (st) renderGraph(st);
  focusStageOn(name);
}

function stageMetrics(stage, count) {
  const vw = Math.max(320, stage.clientWidth || 720);
  const vh = Math.max(260, stage.clientHeight || 380);
  if (count <= 5) {
    const figW = Math.round(Math.max(140, Math.min(230, vw * 0.26)));
    return { vw, vh, dense: false, figW, worldW: vw, pad: 0, gap: 0 };
  }
  const figW = count > 24 ? 118 : count > 12 ? 130 : 148;
  const gap = Math.round(figW * 0.68);
  const pad = Math.round(figW * 0.7);
  const worldW = Math.max(vw, pad * 2 + figW + gap * Math.max(0, count - 1));
  return { vw, vh, dense: true, figW, worldW, pad, gap };
}

function clampStageView() {
  const v = S.stageView;
  if (!v || !v.worldW) return;
  const scaledW = v.worldW * v.scale;
  const margin = 48;
  if (scaledW <= v.vw + 1) v.tx = (v.vw - scaledW) / 2;
  else v.tx = Math.min(margin, Math.max(v.vw - scaledW - margin, v.tx));
  const scaledH = v.vh * v.scale;
  if (scaledH <= v.vh + 1) v.ty = 0;
  else v.ty = Math.min(0, Math.max(v.vh - scaledH, v.ty));
}

function applyStageTransform() {
  const v = S.stageView;
  if (!v) return;
  const wrap = $("#stagePeople");
  const bg = $("#stageBg");
  if (wrap) wrap.style.transform = `translate(${v.tx}px, ${v.ty}px) scale(${v.scale})`;
  if (bg) {
    const maxShift = Math.max(0, v.vw * 0.045);
    const bx = Math.max(-maxShift, Math.min(maxShift, v.tx * 0.035));
    const by = Math.max(-maxShift, Math.min(maxShift, v.ty * 0.035));
    bg.style.transform = `translate(${bx}px, ${by}px) scale(1.1)`;
  }
  const label = $("#stageZoom");
  if (label) label.textContent = `${Math.round(v.scale * 100)}%`;
}

function resetStageView() {
  const v = S.stageView;
  if (!v) return;
  v.scale = 1;
  v.tx = 0;
  v.ty = 0;
  clampStageView();
  applyStageTransform();
}

function focusStageOn(name) {
  const v = S.stageView;
  const st = S.session;
  if (!v || !st || !v.worldW || v.worldW <= v.vw + 4) return;
  const el = [...document.querySelectorAll("[data-fig]")].find((n) => n.dataset.fig === name);
  if (!el) return;
  const center = el.offsetLeft + el.offsetWidth / 2;
  v.scale = Math.max(v.scale, 1);
  v.tx = v.vw / 2 - center * v.scale;
  v.ty = 0;
  clampStageView();
  applyStageTransform();
}

function zoomStageAt(factor, px, py) {
  const v = S.stageView;
  if (!v || v.worldW <= v.vw + 4) return;
  const newScale = Math.max(0.8, Math.min(2.4, v.scale * factor));
  const wx = (px - v.tx) / v.scale;
  const wy = (py - v.ty) / v.scale;
  v.scale = newScale;
  v.tx = px - wx * newScale;
  v.ty = py - wy * newScale;
  clampStageView();
  applyStageTransform();
}

function renderStage() {
  const st = S.session;
  if (!st) return;
  const wrap = $("#stagePeople");
  const stage = $("#stage");
  if (!wrap || !stage) return;
  const people = st.characters || [];
  const m = stageMetrics(stage, people.length);
  const v = S.stageView;
  const actKey = `${st.session_id}:${st.act_idx}`;
  if (v.actKey !== actKey) {
    v.actKey = actKey;
    v.scale = 1;
    v.tx = 0;
    v.ty = 0;
  }
  v.vw = m.vw;
  v.vh = m.vh;
  v.worldW = m.worldW;
  wrap.classList.toggle("has-focus", !!S.character);
  wrap.classList.toggle("dense", m.dense);
  wrap.style.width = `${m.worldW}px`;
  wrap.innerHTML = people.map((c, i) => {
    let style;
    if (!m.dense) {
      const x = ((i + 1) / (people.length + 1)) * 100;
      style = `left:${x}%;width:${m.figW}px;--dy:0px;--s:${0.9 + (i % 3) * 0.05}`;
    } else {
      const x = Math.round(m.pad + m.figW / 2 + m.gap * i);
      style = `left:${x}px;width:${m.figW}px;--dy:${i % 2 ? 16 : 0}px;--s:${0.92 + (i % 3) * 0.04}`;
    }
    const focused = c.name === S.character ? " focused" : "";
    return `<button class="figure${focused}" data-fig="${esc(c.name)}" style="${style}" title="${esc(c.role || c.name)}">
      <img src="${esc(c.portrait_url)}?view=figure" alt="${esc(c.name)}" loading="lazy" />
      ${c.has_new ? '<span class="halo"></span>' : ""}
      <span class="figure-name">${esc(c.name)}</span>
    </button>`;
  }).join("");
  wrap.querySelectorAll("[data-fig]").forEach((el) =>
    el.addEventListener("click", () => {
      if (S.stageView?.suppressClick) return;
      selectCharacter(el.dataset.fig);
    }));
  const many = m.dense && m.worldW > m.vw + 4;
  stage.classList.toggle("many", many);
  $("#stageTools")?.classList.toggle("hidden", !many);
  const hint = $("#stageHint");
  if (hint) hint.textContent = many ? "拖拽场景 · 滚轮缩放 · 点击角色对话" : "点击带有光环的角色开始对话";
  clampStageView();
  applyStageTransform();
}

function renderActProgress() {
  const st = S.session;
  if (!st) return;
  const talk = `${st.act_talks}/${st.act_talk_total}`;
  const clue = `${st.act_clues}/${st.act_clue_total}`;
  $("#actProgress").innerHTML = `<span>交谈 ${talk}</span><span>物证 ${clue}</span>${st.act_ready ? '<b class="ok">可推进</b>' : ""}`;
  const btn = $("#btnAdvance");
  btn.disabled = !st.act_ready;
  btn.title = st.act_ready ? "进入下一幕" : "先与所有角色交谈，并找齐本幕物证";
}

async function refreshState() {
  if (!S.session) return;
  try {
    S.session = await api(`/api/sessions/${S.session.session_id}`);
    renderGame();
  } catch (err) { /* keep last known state */ }
}

function blurCharacter() {
  S.character = null;
  toggleDock(false);
  renderStage();
  if (S.session) renderGraph(S.session);
}

function renderSuggestions() {
  const st = S.session;
  const ch = st?.characters?.find((x) => x.name === S.character);
  const fallback = [
    "案发当时，你在哪里？",
    `关于「${st?.act_title || "这件事"}」，你看到了什么？`,
    "你觉得这件事里谁最可疑？",
  ];
  const tips = ch?.suggestions?.length ? ch.suggestions : fallback;
  $("#suggest").innerHTML = tips.map((t) => `<button class="chip">${esc(t)}</button>`).join("");
  $("#suggest").querySelectorAll(".chip").forEach((b) =>
    b.addEventListener("click", () => {
      $("#chatInput").value = b.textContent;
      sendChat();
    }));
}

function addMsg(role, text, who = "") {
  const box = $("#messages");
  const el = document.createElement("div");
  el.className = `msg ${role}`;
  el.innerHTML = (who ? `<span class="who">${esc(who)}</span>` : "") + esc(text);
  box.appendChild(el);
  box.scrollTop = box.scrollHeight;
}

function pushTrace(trace = [], blocked = false) {
  const box = $("#traceBox");
  trace.forEach((t) => {
    const line = document.createElement("div");
    line.className = blocked || String(t.step).includes("守卫") ? "t-block" : "";
    line.innerHTML = `<span class="t-step">[${esc(t.step)}]</span> <span class="t-detail">${esc(t.detail)}</span>`;
    box.appendChild(line);
  });
  box.scrollTop = box.scrollHeight;
}

function renderGraph(st) {
  const svg = $("#graph");
  const note = $("#graphNote");
  const scopeBtn = $("#btnGraphScope");
  const NS = "http://www.w3.org/2000/svg";
  svg.innerHTML = "";
  const allNodes = st.graph_nodes || [];
  const allEdges = st.graph_edges || [];
  if (scopeBtn) scopeBtn.textContent = S.graphShowAll ? "智能聚焦" : "显示全部";
  if (!allNodes.length) {
    if (note) note.textContent = "本书暂无人物关系数据";
    return;
  }
  const degree = {};
  allEdges.forEach((e) => {
    degree[e.source] = (degree[e.source] || 0) + 1;
    degree[e.target] = (degree[e.target] || 0) + 1;
  });
  const rank = [...allNodes].sort((a, b) =>
    (degree[b.id] || 0) - (degree[a.id] || 0) || (b.trust || 0) - (a.trust || 0));

  let nodes = allNodes;
  let modeNote = "";
  const crowded = allNodes.length > 8;
  if (S.graphShowAll) {
    nodes = rank.slice(0, 16);
    modeNote = nodes.length < allNodes.length
      ? `全部视图：显示前 ${nodes.length}/${allNodes.length} 位人物`
      : `共 ${allNodes.length} 人 · ${allEdges.length} 条关系`;
  } else if (crowded) {
    if (S.character) {
      const keep = new Set([S.character]);
      allEdges.forEach((e) => {
        if (e.source === S.character) keep.add(e.target);
        if (e.target === S.character) keep.add(e.source);
      });
      nodes = allNodes.filter((n) => keep.has(n.id));
      modeNote = `已聚焦「${S.character}」：${nodes.length}/${allNodes.length} 人`;
    } else {
      nodes = rank.slice(0, 12);
      modeNote = `主要人物 ${nodes.length}/${allNodes.length} · 选中角色查看其关系`;
    }
  } else {
    modeNote = S.character
      ? `共 ${allNodes.length} 人 · 已高亮「${S.character}」`
      : `共 ${allNodes.length} 人 · ${allEdges.length} 条关系`;
  }
  if (note) note.textContent = modeNote;

  const ids = new Set(nodes.map((n) => n.id));
  const edges = allEdges.filter((e) => ids.has(e.source) && ids.has(e.target));
  const n = nodes.length;
  const W = 300, cx = W / 2, cy = 98;
  const dense = n > 8;
  const rx = n <= 1 ? 0 : dense ? 116 : 64;
  const ry = n <= 1 ? 0 : dense ? 64 : 58;
  const pos = {};
  nodes.forEach((node, i) => {
    const a = -Math.PI / 2 + (i * 2 * Math.PI) / Math.max(1, n);
    pos[node.id] = n === 1 ? [cx, cy] : [cx + rx * Math.cos(a), cy + ry * Math.sin(a)];
  });
  edges.forEach((e) => {
    const a = pos[e.source], b = pos[e.target];
    if (!a || !b) return;
    const active = S.character && (e.source === S.character || e.target === S.character);
    const line = document.createElementNS(NS, "line");
    line.setAttribute("x1", a[0]); line.setAttribute("y1", a[1]);
    line.setAttribute("x2", b[0]); line.setAttribute("y2", b[1]);
    line.setAttribute("stroke", active ? "#c9a45c" : "#4a3a27");
    line.setAttribute("stroke-width", active ? "1.5" : "1");
    line.setAttribute("opacity", active ? "0.95" : "0.55");
    if (!active) line.setAttribute("stroke-dasharray", "3 3");
    const title = document.createElementNS(NS, "title");
    title.textContent = `${e.source} → ${e.target}${e.label ? "：" + e.label : ""}`;
    line.appendChild(title);
    svg.appendChild(line);
    if (edges.length <= 10 && n <= 10) {
      const label = document.createElementNS(NS, "text");
      label.setAttribute("x", (a[0] + b[0]) / 2);
      label.setAttribute("y", (a[1] + b[1]) / 2 - 2);
      label.setAttribute("text-anchor", "middle");
      label.setAttribute("fill", active ? "#e8cf95" : "#8a7a60");
      label.setAttribute("font-size", "7");
      label.textContent = (e.label || "").slice(0, 5);
      svg.appendChild(label);
    }
  });
  const radius = dense ? 9.5 : 12.5;
  nodes.forEach((node) => {
    const [x, y] = pos[node.id];
    const selected = node.id === S.character;
    const g = document.createElementNS(NS, "g");
    g.setAttribute("class", "graph-node");
    g.style.cursor = "pointer";
    const circle = document.createElementNS(NS, "circle");
    circle.setAttribute("cx", x); circle.setAttribute("cy", y);
    circle.setAttribute("r", radius);
    circle.setAttribute("fill", selected ? "#3a2c1d" : "#221a13");
    circle.setAttribute("stroke", selected ? "#e8cf95" : "#6b5427");
    circle.setAttribute("stroke-width", selected ? "2" : "1");
    g.appendChild(circle);
    const initial = document.createElementNS(NS, "text");
    initial.setAttribute("x", x); initial.setAttribute("y", y + (dense ? 3 : 4));
    initial.setAttribute("text-anchor", "middle");
    initial.setAttribute("fill", selected ? "#f4e3bd" : "#d9c9a8");
    initial.setAttribute("font-size", dense ? "8" : "9.5");
    initial.textContent = (node.label || "?").slice(0, 1);
    g.appendChild(initial);
    const name = document.createElementNS(NS, "text");
    name.setAttribute("x", x); name.setAttribute("y", y + radius + 11);
    name.setAttribute("text-anchor", "middle");
    name.setAttribute("fill", selected ? "#f4e3bd" : "#b9a98c");
    name.setAttribute("font-size", dense ? "7.5" : "9");
    name.textContent = (node.label || "").slice(0, dense ? 5 : 6);
    g.appendChild(name);
    const title = document.createElementNS(NS, "title");
    title.textContent = `${node.label}（信任 ${node.trust ?? 0}）`;
    g.appendChild(title);
    g.addEventListener("click", () => {
      if (S.character === node.id) {
        blurCharacter();
        return;
      }
      selectCharacter(node.id);
    });
    svg.appendChild(g);
  });
}

async function sendChat() {
  if (S.busy) return;
  const input = $("#chatInput");
  const text = input.value.trim();
  if (!text) return;
  if (!S.character) return toast("先在左边选择一位角色");
  S.busy = true;
  input.value = "";
  addMsg("player", text, "你");
  try {
    const res = await api(`/api/sessions/${S.session.session_id}/chat`, {
      method: "POST",
      body: JSON.stringify({ character: S.character, text }),
    });
    addMsg("npc", res.reply, S.character);
    pushTrace(res.trace, res.blocked);
    updateState(res);
    if (res.new_evidence?.length) res.new_evidence.forEach((c) => toast(`获得线索：${c.name}`));
    const me = S.session.characters.find((x) => x.name === S.character);
    if (me) me.has_new = false;
    await refreshState();
  } catch (err) {
    addMsg("system", `出错了：${err.message || err}`);
  } finally {
    S.busy = false;
  }
}

function updateState(res) {
  const c = S.session.characters.find((x) => x.name === S.character);
  if (!c) return;
  const beforePanic = c.panic;
  c.trust = res.trust;
  c.panic = res.panic;
  c.mood = res.mood;
  $("#mTrust").textContent = c.trust;
  $("#mPanic").textContent = c.panic;
  $("#chatMood").textContent = `${c.role || "当事人"} · 情绪：${c.mood}`;
  const jumped = res.panic - beforePanic >= 15 || res.panic >= 60;
  if (jumped) {
    const fig = document.querySelector(`[data-fig="${S.character}"]`);
    if (fig && !window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      fig.classList.add("nervous");
      setTimeout(() => fig.classList.remove("nervous"), 1600);
    }
  }
}

async function presentEvidence(code) {
  if (!S.character) return toast("先选择要出示给谁");
  try {
    const res = await api(`/api/sessions/${S.session.session_id}/evidence`, {
      method: "POST",
      body: JSON.stringify({ character: S.character, code }),
    });
    addMsg("system", `（你向${S.character}出示了物证）`);
    addMsg("npc", res.reply, S.character);
    pushTrace(res.trace);
    updateState(res);
    await refreshState();
  } catch (err) {
    toast(String(err.message || err));
  }
}

async function openLog() {
  if (!S.session) return toast("先进一局游戏");
  $("#logOverlay").classList.remove("hidden");
  const b = S.briefing || {};
  let turns = [];
  try { turns = await api(`/api/sessions/${S.session.session_id}/history`); } catch (err) { /* ignore */ }
  const brief = `<section><h3>前情提要</h3>
    <p><b>时间</b> ${esc(b.time || "—")} · <b>地点</b> ${esc(b.place || "—")} · <b>身份</b> ${esc(b.your_role || "—")}</p>
    <p>${esc(b.you_are || "")}</p><p>${esc(b.incident || "")}</p>
    <p class="muted">${esc(b.objective || "")}</p></section>`;
  const rows = turns.map((t) =>
    `<div class="log-turn ${t.role}"><b>${t.role === "player" ? "你" : esc(t.character || "NPC")}</b>：${esc(t.content)}</div>`
  ).join("");
  $("#logBody").innerHTML = brief + `<section><h3>对话记录（${turns.length}）</h3>${rows || '<p class="muted">还没有对话。</p>'}</section>`;
}

function openAccuse() {
  if (!S.session) return toast("先进一局游戏");
  $("#accuseModal").classList.remove("hidden");
  $("#accuseName").value = "";
  $("#accuseResult").textContent = "";
  $("#accuseResult").className = "accuse-result";
  $("#accuseChoice").classList.add("hidden");
  const st = S.session;
  $("#accuseHint").textContent = st.can_accuse
    ? "证据链已完整。输入你认定的凶手姓名。"
    : `关键物证还差 ${st.accuse_missing} 件；此时指认会被驳回。`;
}

async function submitAccuse() {
  const name = $("#accuseName").value.trim();
  if (!name) return toast("输入一个名字");
  try {
    const res = await api(`/api/sessions/${S.session.session_id}/guess`, {
      method: "POST", body: JSON.stringify({ name }),
    });
    const box = $("#accuseResult");
    box.textContent = res.message;
    box.className = "accuse-result " + (res.correct ? "win" : res.locked ? "locked" : "lose");
    pushTrace(res.trace);
    if (res.correct) $("#accuseChoice").classList.remove("hidden");
  } catch (err) {
    toast(String(err.message || err));
  }
}

/* ---------------- events ---------------- */

$("#btnBriefingBack").addEventListener("click", async () => { show("Shelf"); await loadBooks(); });
$("#btnStartGame").addEventListener("click", enterGame);
$("#btnSend").addEventListener("click", sendChat);
$("#chatInput").addEventListener("keydown", (e) => { if (e.key === "Enter") sendChat(); });

$("#btnSearch").addEventListener("click", async () => {
  if (!S.session) return;
  try {
    const res = await api(`/api/sessions/${S.session.session_id}/search`, { method: "POST" });
    addMsg("system", res.message);
    pushTrace(res.trace);
    if (res.clue) toast(`获得线索：${res.clue.name}`);
    await refreshState();
  } catch (err) { toast(String(err.message || err)); }
});

$("#btnAdvance").addEventListener("click", async () => {
  if (!S.session) return;
  try {
    const state = await api(`/api/sessions/${S.session.session_id}/advance`, { method: "POST" });
    S.session = state;
    blurCharacter();
    renderGame();
    $("#stage").classList.add("scene-swap");
    setTimeout(() => $("#stage").classList.remove("scene-swap"), 700);
    addMsg("system", `进入 ${state.act_title}：${state.act_goal || ""}`);
    pushTrace([{ step: "推进", detail: `当前第 ${state.act_idx}/${state.act_count} 幕，记忆随之解锁` }]);
  } catch (err) { toast(String(err.message || err)); }
});

$("#btnGuess").addEventListener("click", openAccuse);
$("#btnBlur").addEventListener("click", blurCharacter);
$("#logFab").addEventListener("click", openLog);
$("#logClose").addEventListener("click", () => $("#logOverlay").classList.add("hidden"));
$("#accuseClose").addEventListener("click", () => $("#accuseModal").classList.add("hidden"));
$("#accuseConfirm").addEventListener("click", submitAccuse);
$("#accuseContinue").addEventListener("click", () => { $("#accuseModal").classList.add("hidden"); toast("继续调查"); });
$("#accuseEnd").addEventListener("click", () => { $("#accuseModal").classList.add("hidden"); openLog(); });

$("#btnExport").addEventListener("click", () => {
  if (!S.session) return toast("先进一局游戏");
  window.open(`/api/sessions/${S.session.session_id}/export`, "_blank");
});

$("#btnBack").addEventListener("click", async () => { show("Shelf"); await loadBooks(); });
$("#brandHome").addEventListener("click", async () => { show("Shelf"); await loadBooks(); });

/* ---------------- act review ---------------- */

async function openReview(bookId) {
  try {
    S.review = await api(`/api/books/${bookId}/acts`);
    show("Review");
    renderReview();
  } catch (err) {
    toast(String(err.message || err));
  }
}

function renderReview() {
  const data = S.review;
  $("#reviewTitle").textContent = `分幕校对 · ${data.title}`;
  $("#reviewActs").innerHTML = data.acts.map((a) => `
    <div class="act-edit">
      <label>第 ${a.idx} 幕标题<input data-act-title="${a.idx}" value="${esc(a.title)}"></label>
      <label>玩家目标<input data-act-goal="${a.idx}" value="${esc(a.goal || "")}"></label>
      <div class="muted small">事件数：<span data-count="${a.idx}">0</span></div>
    </div>`).join("");
  $("#reviewBeats").innerHTML = data.beats.map((b, i) => `
    <div class="beat-row">
      <span class="beat-idx">${String(i + 1).padStart(2, "0")}</span>
      <span class="beat-text ${b.is_key ? "key" : ""}">${esc(b.what)}</span>
      <select data-beat="${b.id}">
        ${data.acts.map((a) => `<option value="${a.idx}" ${a.idx === b.act_idx ? "selected" : ""}>第 ${a.idx} 幕</option>`).join("")}
      </select>
    </div>`).join("");
  document.querySelectorAll("[data-beat]").forEach((sel) => sel.addEventListener("change", updateReviewCounts));
  updateReviewCounts();
  const killerSel = $("#reviewKiller");
  const chars = data.characters || [];
  const currentKiller = data.killer || "";
  const options = [`<option value="">（未设置，暂不判定）</option>`].concat(
    chars.map((name) => `<option value="${esc(name)}" ${name === currentKiller ? "selected" : ""}>${esc(name)}</option>`),
  );
  if (currentKiller && !chars.includes(currentKiller)) {
    options.push(`<option value="${esc(currentKiller)}" selected>${esc(currentKiller)}（不在当前可审问角色中）</option>`);
  }
  killerSel.innerHTML = options.join("");
  $("#reviewSolution").value = data.solution || "";
}

function updateReviewCounts() {
  const counts = {};
  document.querySelectorAll("[data-beat]").forEach((sel) => {
    counts[sel.value] = (counts[sel.value] || 0) + 1;
  });
  document.querySelectorAll("[data-count]").forEach((el) => {
    el.textContent = counts[el.dataset.count] || 0;
  });
}

async function saveReview() {
  const acts = [...document.querySelectorAll("[data-act-title]")].map((input) => {
    const idx = Number(input.dataset.actTitle);
    const goalInput = document.querySelector(`[data-act-goal="${idx}"]`);
    return { idx, title: input.value.trim() || `第 ${idx} 幕`, goal: (goalInput?.value || "").trim() };
  });
  const assignments = {};
  document.querySelectorAll("[data-beat]").forEach((sel) => {
    assignments[sel.dataset.beat] = Number(sel.value);
  });
  const killer = $("#reviewKiller").value.trim();
  const solution = $("#reviewSolution").value.trim();
  try {
    await api(`/api/books/${S.review.book_id}/acts`, {
      method: "PUT", body: JSON.stringify({ acts, assignments, killer, solution }),
    });
    toast(killer ? "分幕与真相设置已保存，记忆与物证已按新幕重算" : "分幕已保存（未设置标准答案）");
    await openReview(S.review.book_id);
  } catch (err) {
    toast(String(err.message || err));
  }
}

$("#btnReviewBack").addEventListener("click", async () => { show("Shelf"); await loadBooks(); });
$("#btnReviewSave").addEventListener("click", saveReview);

/* ---------------- art integration ---------------- */

function renderArtInfo(info) {
  const chips = (list) => list.map((n) => `<span class="chip">${esc(n)}</span>`).join("");
  $("#artRequired").innerHTML = `
    <div class="muted small">本书需要的文件名（文件名即角色名，场景用 scene_N）：</div>
    <div class="chips">${chips(info.required || [])}</div>
    <div class="muted small">已导入：${info.present?.length ? esc(info.present.join("、")) : "无"}</div>
    <div class="muted small">仍缺少：${info.missing?.length ? esc(info.missing.join("、")) : "无（全部齐全）"}</div>`;
  const looks = Object.keys(info.looks || {}).length;
  $("#artStatus").textContent = looks ? `已有 ${looks} 条 Ollama 外观设定` : "";
}

async function openArtModal(bookId) {
  S.artBook = bookId;
  $("#artModal").classList.remove("hidden");
  $("#artResult").classList.add("hidden");
  $("#artFiles").value = "";
  $("#artStatus").textContent = "读取中…";
  try {
    const info = await api(`/api/books/${bookId}/art`);
    S.artInfo = info;
    $("#artTitle").textContent = `导入立绘与场景 · ${info.title}`;
    if (info.wanxiang_url) $("#artWanxiang").href = info.wanxiang_url;
    renderArtInfo(info);
  } catch (err) {
    $("#artStatus").textContent = String(err.message || err);
  }
}

$("#artClose")?.addEventListener("click", () => $("#artModal").classList.add("hidden"));

$("#artUploadBtn")?.addEventListener("click", async () => {
  const input = $("#artFiles");
  if (!input.files?.length) return toast("先选择图片文件");
  const bookId = S.artBook;
  const fd = new FormData();
  for (const f of input.files) fd.append("files", f, f.name);
  if ($("#artRemoveBg").checked) fd.append("remove_bg", "true");
  const btn = $("#artUploadBtn");
  btn.disabled = true;
  btn.textContent = "导入中…";
  try {
    const res = await fetch(`/api/books/${bookId}/art/upload`, { method: "POST", body: fd });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data?.error?.message || `${res.status} ${res.statusText}`);
    const lines = [];
    if (data.saved?.length) lines.push(`已导入：${data.saved.map((x) => x.name).join("、")}`);
    for (const item of data.rejected || []) lines.push(`跳过 ${item.filename}：${item.reason}`);
    if (data.missing?.length) lines.push(`仍缺少：${data.missing.join("、")}`);
    $("#artResult").textContent = lines.join("\n");
    $("#artResult").classList.remove("hidden");
    toast(data.saved?.length ? `已写入 ${data.saved.length} 张立绘/场景` : "没有文件被导入");
    input.value = "";
    const info = await api(`/api/books/${bookId}/art`);
    S.artInfo = info;
    renderArtInfo(info);
  } catch (err) {
    toast(String(err.message || err));
  } finally {
    btn.disabled = false;
    btn.textContent = "导入到本书";
  }
});

$("#artOllamaBtn")?.addEventListener("click", async () => {
  const bookId = S.artBook;
  const btn = $("#artOllamaBtn");
  btn.disabled = true;
  btn.textContent = "Ollama 生成中…";
  try {
    const res = await api(`/api/books/${bookId}/art/ollama`, { method: "POST", body: JSON.stringify({}) });
    const looks = res.generated || {};
    $("#artResult").textContent = Object.entries(looks).map(([k, v]) => `${k}：${v}`).join("\n");
    $("#artResult").classList.remove("hidden");
    toast(`已用 ${res.provider} 生成 ${Object.keys(looks).length} 条外观设定（无图角色使用 SVG）`);
  } catch (err) {
    toast(String(err.message || err));
  } finally {
    btn.disabled = false;
    btn.textContent = "用 Ollama 生成立绘（SVG）";
  }
});

/* ---------------- settings ---------------- */

async function openSettings() {
  $("#modal").classList.remove("hidden");
  try {
    const [info, cache] = await Promise.all([api("/api/admin/llm"), api("/api/admin/cache")]);
    $("#modelInfo").innerHTML = `
      <span>Profile</span><span>${esc(info.profile)}</span>
      <span>Provider</span><span>${esc(info.provider)}</span>
      <span>编译模型</span><span>${esc(info.compile_model)}</span>
      <span>对话模型</span><span>${esc(info.npc_model)}</span>
      <span>keep_alive</span><span>${esc(String(info.keep_alive ?? "—"))}</span>
      <span>地址</span><span>${esc(info.base_url || "—")}</span>
      <span>缓存</span><span>${cache.entries} 条 · 命中 ${cache.hits} 次</span>`;
  } catch (err) {
    $("#modelInfo").textContent = String(err.message || err);
  }
}

$("#btnSettings").addEventListener("click", openSettings);
$("#btnCloseModal").addEventListener("click", () => $("#modal").classList.add("hidden"));
$("#btnWarmup").addEventListener("click", async () => {
  try { toast((await api("/api/admin/llm/warmup", { method: "POST" })).message); }
  catch (err) { toast(String(err.message || err)); }
});
$("#btnUnload").addEventListener("click", async () => {
  try { toast((await api("/api/admin/llm/unload", { method: "POST" })).message); }
  catch (err) { toast(String(err.message || err)); }
});

/* ---------------- stage pan / zoom & panel controls ---------------- */

$("#charFilter")?.addEventListener("input", (e) => {
  S.charFilter = e.target.value;
  if (S.session) renderChars();
});

$("#btnGraphScope")?.addEventListener("click", () => {
  S.graphShowAll = !S.graphShowAll;
  if (S.session) renderGraph(S.session);
});

$("#btnStageReset")?.addEventListener("click", resetStageView);
$("#btnStageZoomIn")?.addEventListener("click", () => {
  const v = S.stageView;
  zoomStageAt(1.2, (v?.vw || 0) / 2, (v?.vh || 0) / 2);
});
$("#btnStageZoomOut")?.addEventListener("click", () => {
  const v = S.stageView;
  zoomStageAt(1 / 1.2, (v?.vw || 0) / 2, (v?.vh || 0) / 2);
});

(function bindStagePanZoom() {
  const stage = $("#stage");
  if (!stage) return;
  stage.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    if (e.target.closest(".stage-tools")) return;
    const v = S.stageView;
    if (!v || v.worldW <= v.vw + 4) return;
    const start = { x: e.clientX, y: e.clientY, tx: v.tx, ty: v.ty, moved: false };
    const onMove = (ev) => {
      const dx = ev.clientX - start.x;
      const dy = ev.clientY - start.y;
      if (!start.moved && Math.hypot(dx, dy) < 5) return;
      start.moved = true;
      S.stageView.suppressClick = true;
      stage.classList.add("dragging");
      v.tx = start.tx + dx;
      v.ty = start.ty + dy;
      clampStageView();
      applyStageTransform();
    };
    const onUp = () => {
      window.removeEventListener("pointermove", onMove);
      window.removeEventListener("pointerup", onUp);
      window.removeEventListener("pointercancel", onUp);
      stage.classList.remove("dragging");
      if (start.moved) setTimeout(() => { S.stageView.suppressClick = false; }, 60);
    };
    window.addEventListener("pointermove", onMove);
    window.addEventListener("pointerup", onUp);
    window.addEventListener("pointercancel", onUp);
  });
  stage.addEventListener("wheel", (e) => {
    const v = S.stageView;
    if (!v || v.worldW <= v.vw + 4) return;
    e.preventDefault();
    const rect = stage.getBoundingClientRect();
    zoomStageAt(e.deltaY < 0 ? 1.12 : 1 / 1.12, e.clientX - rect.left, e.clientY - rect.top);
  }, { passive: false });
  stage.addEventListener("dblclick", (e) => {
    if (e.target.closest(".figure, .stage-tools")) return;
    resetStageView();
  });
  let resizeTimer = null;
  window.addEventListener("resize", () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => { if (S.session) renderStage(); }, 150);
  });
})();

/* ---------------- boot ---------------- */

(async function boot() {
  await loadHealth();
  try { await loadBooks(); } catch (err) { toast(String(err.message || err)); }
  if (S.health?.provider === "mock") {
    toast("离线引擎：可完整试玩与导入编译（规则抽取），配置 Ollama 后自动切换");
  }
})();

$("#btnImport").addEventListener("click", async () => {
  const title = $("#impTitle").value.trim();
  const text = $("#impText").value.trim();
  if (!title) return toast("先给这本书起个名字");
  if (text.length < 50) return toast("文本太短了，至少 50 字");
  const btn = $("#btnImport");
  btn.disabled = true;
  btn.textContent = "编译中…";
  try {
    const info = await api("/api/books/import", {
      method: "POST",
      body: JSON.stringify({ title, text, profile: $("#impProfile").value || null }),
    });
    if (info.cached) {
      toast("命中编译缓存，秒级加载完成");
    } else {
      setJobUI({ step: "排队中", progress: 0, log: [] });
      const job = await pollJob(info.job_id);
      toast(job.status === "done" ? "编译完成，进入书架" : `编译失败：${job.message || ""}`);
    }
    $("#impText").value = "";
    await loadBooks();
    await loadHealth();
  } catch (err) {
    toast(String(err.message || err));
  } finally {
    btn.disabled = false;
    btn.textContent = "开始编译";
  }
});
