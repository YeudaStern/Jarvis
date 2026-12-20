const state = {
  user: null,
  settings: null,
  stats: null,
  sessionId: null,
  mode: "assistant",
  authMode: "login",
  isStreaming: false,
  attachedFile: null,
  lastUserMessage: "",
};

const el = {
  authScreen: document.getElementById("authScreen"),
  appShell: document.getElementById("appShell"),
  authForm: document.getElementById("authForm"),
  authUsername: document.getElementById("authUsername"),
  authPassword: document.getElementById("authPassword"),
  authDisplayName: document.getElementById("authDisplayName"),
  displayNameField: document.getElementById("displayNameField"),
  authRemember: document.getElementById("authRemember"),
  authError: document.getElementById("authError"),
  authSubmitBtn: document.getElementById("authSubmitBtn"),

  sidebar: document.getElementById("sidebar"),
  toggleSidebarBtn: document.getElementById("toggleSidebarBtn"),
  agentNameTitle: document.getElementById("agentNameTitle"),
  welcomeAgentName: document.getElementById("welcomeAgentName"),
  welcomeUserName: document.getElementById("welcomeUserName"),
  userGreeting: document.getElementById("userGreeting"),
  sidebarUserName: document.getElementById("sidebarUserName"),
  userAvatarLetter: document.getElementById("userAvatarLetter"),
  newChatBtn: document.getElementById("newChatBtn"),
  modelSelect: document.getElementById("modelSelect"),
  thinkingSelect: document.getElementById("thinkingSelect"),
  webSearchToggle: document.getElementById("webSearchToggle"),
  themeToggleBtn: document.getElementById("themeToggleBtn"),
  messagesViewport: document.getElementById("messagesViewport"),
  welcomeScreen: document.getElementById("welcomeScreen"),
  messagesList: document.getElementById("messagesList"),
  chatForm: document.getElementById("chatForm"),
  messageInput: document.getElementById("messageInput"),
  sendBtn: document.getElementById("sendBtn"),
  fileInput: document.getElementById("fileInput"),
  voiceBtn: document.getElementById("voiceBtn"),
  quickImgBtn: document.getElementById("quickImgBtn"),
  attachmentPreview: document.getElementById("attachmentPreview"),
  attachmentName: document.getElementById("attachmentName"),
  removeAttachmentBtn: document.getElementById("removeAttachmentBtn"),
  sessionsList: document.getElementById("sessionsList"),
  memoryList: document.getElementById("memoryList"),
  tasksList: document.getElementById("tasksList"),
  notesList: document.getElementById("notesList"),
  sitesList: document.getElementById("sitesList"),
  memoryCount: document.getElementById("memoryCount"),
  tasksCount: document.getElementById("tasksCount"),
  notesCount: document.getElementById("notesCount"),
  sitesCount: document.getElementById("sitesCount"),
  toastContainer: document.getElementById("toastContainer"),
};

if (window.marked) marked.setOptions({ breaks: true, gfm: true });

function escapeHtml(str) {
  return (str || "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function showToast(msg) {
  const div = document.createElement("div");
  div.className = "toast";
  div.textContent = msg;
  el.toastContainer.appendChild(div);
  setTimeout(() => div.remove(), 5500);
}

function scrollToBottom() {
  el.messagesViewport.scrollTop = el.messagesViewport.scrollHeight;
}

const LANG_TO_EXT = {
  python: "py", py: "py", javascript: "js", js: "js", typescript: "ts", ts: "ts",
  html: "html", css: "css", json: "json", markdown: "md", md: "md",
  sql: "sql", bash: "sh", sh: "sh", csv: "csv", xml: "xml", yaml: "yaml",
};

const EXT_OPTIONS = ["py", "html", "js", "ts", "css", "json", "md", "txt", "sql", "csv", "sh"];

function downloadTextFile(filename, content) {
  const blob = new Blob([content], { type: "text/plain;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

function renderMarkdown(text) {
  const wrapper = document.createElement("div");
  if (!window.marked) {
    wrapper.innerHTML = escapeHtml(text).replace(/\n/g, "<br>");
    return wrapper;
  }
  wrapper.innerHTML = marked.parse(text || "");

  wrapper.querySelectorAll("pre").forEach((pre) => {
    const code = pre.querySelector("code");
    if (!code) return;
    if (window.hljs) hljs.highlightElement(code);

    const cls = Array.from(code.classList).find((c) => c.startsWith("language-")) || "";
    const lang = cls.replace("language-", "").toLowerCase() || "txt";
    const defaultExt = LANG_TO_EXT[lang] || "txt";

    const box = document.createElement("div");
    box.className = "code-block-wrap";

    const toolbar = document.createElement("div");
    toolbar.className = "code-toolbar";
    toolbar.innerHTML = `<span>${escapeHtml(lang.toUpperCase())}</span>`;

    const actions = document.createElement("div");
    actions.className = "code-toolbar-actions";

    const extSelect = document.createElement("select");
    extSelect.className = "code-ext-select";
    EXT_OPTIONS.forEach((ext) => {
      const opt = document.createElement("option");
      opt.value = ext;
      opt.textContent = `.${ext}`;
      if (ext === defaultExt) opt.selected = true;
      extSelect.appendChild(opt);
    });

    const dlBtn = document.createElement("button");
    dlBtn.type = "button";
    dlBtn.className = "code-btn";
    dlBtn.textContent = "⬇ הורד קובץ";
    dlBtn.addEventListener("click", () => {
      downloadTextFile(`jarvis-code.${extSelect.value}`, code.innerText);
      showToast(`הקובץ jarvis-code.${extSelect.value} הורד!`);
    });

    const copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "code-btn";
    copyBtn.textContent = "העתק";
    copyBtn.addEventListener("click", () => {
      navigator.clipboard.writeText(code.innerText);
      copyBtn.textContent = "הועתק ✓";
      setTimeout(() => (copyBtn.textContent = "העתק"), 1400);
    });

    actions.appendChild(extSelect);
    actions.appendChild(dlBtn);
    actions.appendChild(copyBtn);
    toolbar.appendChild(actions);

    pre.parentNode.insertBefore(box, pre);
    box.appendChild(toolbar);
    box.appendChild(pre);
  });

  // Make /sites/ links open in new tab nicely
  wrapper.querySelectorAll("a").forEach((a) => {
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  });

  return wrapper;
}

const TOOL_LABELS = {
  remember_fact: "🧠 שמירה בזיכרון",
  recall_facts: "🧠 שליפה מהזיכרון",
  forget_fact: "🗑️ מחיקה מהזיכרון",
  search_memory: "🔎 חיפוש בזיכרון",
  add_task: "✅ הוספת משימה",
  list_tasks: "📋 בדיקת משימות",
  complete_task: "☑️ השלמת משימה",
  delete_task: "🗑️ מחיקת משימה",
  save_note: "📝 שמירת פתק",
  search_notes: "📝 חיפוש פתקים",
  schedule_reminder: "⏰ קביעת תזכורת",
  list_reminders: "⏰ בדיקת תזכורות",
  get_current_datetime: "🕒 שעה ותאריך",
  calculate: "🧮 חישוב",
  web_search: "🌐 חיפוש באינטרנט",
  fetch_webpage: "🔗 קריאת דף",
  export_file: "📦 ייצוא קובץ",
  generate_image: "🖼️ מגנרט תמונה",
  create_website: "🎨 בונה אתר מעוצב",
  list_websites: "🌐 האתרים שלי",
};

function toolLabel(name, args) {
  const base = TOOL_LABELS[name] || `🛠️ ${name}`;
  if (args && args.query) return `${base}: ${args.query}`;
  if (args && args.title) return `${base}: ${args.title}`;
  if (args && args.key) return `${base}: ${args.key}`;
  if (args && args.filename) return `${base}: ${args.filename}`;
  return base;
}

function createHelmetSVG() {
  return `
    <svg class="helmet-svg" viewBox="0 0 64 64" fill="none" xmlns="http://www.w3.org/2000/svg">
      <rect x="2" y="2" width="60" height="60" rx="16" fill="#0b0f19" stroke="#38bdf8" stroke-opacity="0.4" stroke-width="1.5"/>
      <path d="M32 7C21 7 14 14.5 14 25.5L16.5 43.5L23.5 54L32 56.5L40.5 54L47.5 43.5L50 25.5C50 14.5 43 7 32 7Z" fill="#dc2626"/>
      <path d="M26 8.5L27.5 20H36.5L38 8.5C36 7.5 34 7 32 7C30 7 28 7.5 26 8.5Z" fill="#991b1b"/>
      <path d="M20 20.5L26 20.5L27.5 23.5H36.5L38 20.5L44 20.5L45.5 34L41.5 44.5L36.5 49.5H27.5L22.5 44.5L18.5 34L20 20.5Z" fill="#f59e0b"/>
      <path d="M26.5 48.5H37.5L35.5 53H28.5L26.5 48.5Z" fill="#991b1b"/>
      <path d="M21 29.5L29.5 31L28.5 33.8L21.8 32.5L21 29.5Z" fill="#38bdf8"/>
      <path d="M43 29.5L34.5 31L35.5 33.8L42.2 32.5L43 29.5Z" fill="#38bdf8"/>
      <path d="M27.5 44.8H36.5" stroke="#78350f" stroke-width="1.8" stroke-linecap="round"/>
    </svg>
  `;
}

function createThinkingWidget(initialThinkingText = "", isLive = true) {
  const bar = document.createElement("div");
  bar.className = `jarvis-thinking-bar ${isLive ? "is-thinking" : ""}`;
  bar.innerHTML = `
    <div class="helmet-loader-wrap ${isLive ? "is-thinking" : ""}">${createHelmetSVG()}</div>
    <div class="thinking-meta">
      <div class="thinking-header-row">
        <span class="thinking-status-text">${isLive ? "חושב ומנתח..." : "תהליך חשיבה"}</span>
        <button type="button" class="thinking-toggle-btn">${isLive ? "הסתר" : "הצג חשיבה"}</button>
      </div>
      ${isLive ? '<div class="thinking-shimmer"></div>' : ""}
      <div class="thinking-body ${isLive ? "" : "hidden"}">${escapeHtml(initialThinkingText)}</div>
    </div>
  `;
  const toggleBtn = bar.querySelector(".thinking-toggle-btn");
  const bodyEl = bar.querySelector(".thinking-body");
  toggleBtn.addEventListener("click", () => {
    const nowHidden = bodyEl.classList.toggle("hidden");
    toggleBtn.textContent = nowHidden ? "הצג חשיבה" : "הסתר";
  });
  return bar;
}

// --- Theme & Settings Application ---

function applyTheme(themeMode, accentTheme) {
  const mode = themeMode === "light" ? "light" : "dark";
  const accent = accentTheme || "ironman";
  document.documentElement.setAttribute("data-theme", mode);
  document.documentElement.setAttribute("data-accent", accent);
  el.themeToggleBtn.textContent = mode === "light" ? "🌙" : "☀️";
  localStorage.setItem("jarvis_theme", mode);
  localStorage.setItem("jarvis_accent", accent);
}

function applyUserSettings(settings, user) {
  state.settings = settings;
  state.user = user;
  const aName = settings.agent_name || "Jarvis";
  el.agentNameTitle.textContent = aName;
  el.welcomeAgentName.textContent = aName;
  document.title = `${aName} · Personal AI OS`;

  const dName = user.display_name || user.username;
  el.welcomeUserName.textContent = dName;
  el.sidebarUserName.textContent = dName;
  el.userGreeting.textContent = `@${user.username}`;
  el.userAvatarLetter.textContent = dName.charAt(0).toUpperCase();

  applyTheme(settings.theme_mode, settings.accent_theme);

  if (settings.default_model) el.modelSelect.value = settings.default_model;
  if (settings.default_thinking) el.thinkingSelect.value = settings.default_thinking;
  setActiveMode(settings.default_mode || "assistant");
}

function setActiveMode(mode) {
  state.mode = mode;
  document.querySelectorAll(".mode-pill").forEach((p) => {
    p.classList.toggle("active", p.dataset.mode === mode);
  });
}

// --- Auth Flow ---

async function bootstrap() {
  const savedTheme = localStorage.getItem("jarvis_theme");
  const savedAccent = localStorage.getItem("jarvis_accent");
  if (savedTheme) applyTheme(savedTheme, savedAccent || "ironman");

  const cfg = await fetch("/api/config").then((r) => r.json());
  el.modelSelect.innerHTML = "";
  cfg.models.forEach((m) => {
    const opt = document.createElement("option");
    opt.value = m.id;
    opt.textContent = `${m.name} (${m.badge})`;
    el.modelSelect.appendChild(opt);
  });

  const me = await fetch("/api/auth/me").then((r) => r.json());
  if (!me.authenticated) {
    el.authScreen.classList.remove("hidden");
    el.appShell.classList.add("hidden");
    return;
  }

  enterApp(me);
}

async function enterApp(authData) {
  el.authScreen.classList.add("hidden");
  el.appShell.classList.remove("hidden");
  state.stats = authData.stats;
  applyUserSettings(authData.settings, authData.user);
  await Promise.all([loadSessions(), loadMemory(), loadTasks(), loadNotes(), loadWebsites(), refreshChannelsStatus()]);
}

document.querySelectorAll(".auth-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".auth-tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.authMode = tab.dataset.mode;
    el.displayNameField.classList.toggle("hidden", state.authMode !== "register");
    el.authSubmitBtn.textContent = state.authMode === "register" ? "צור חשבון והיכנס" : "כניסה למערכת";
    el.authError.classList.add("hidden");
  });
});

el.authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  el.authError.classList.add("hidden");
  const endpoint = state.authMode === "register" ? "/api/auth/register" : "/api/auth/login";
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      username: el.authUsername.value.trim(),
      password: el.authPassword.value,
      display_name: el.authDisplayName.value.trim(),
      remember: el.authRemember.checked,
    }),
  });
  const data = await resp.json();
  if (!resp.ok) {
    el.authError.textContent = data.detail || "שגיאת התחברות";
    el.authError.classList.remove("hidden");
    return;
  }
  el.authForm.reset();
  enterApp(data);
});

// --- Loaders ---

async function loadSessions() {
  const data = await fetch("/api/sessions").then((r) => r.json());
  const sessions = data.sessions || [];
  el.sessionsList.innerHTML = "";
  if (!sessions.length) {
    el.sessionsList.innerHTML = `<div class="empty-hint">אין עדיין שיחות. התחל שיחה חדשה!</div>`;
    return;
  }
  sessions.forEach((s) => {
    const item = document.createElement("div");
    item.className = `session-item ${s.id === state.sessionId ? "active" : ""}`;
    item.innerHTML = `
      <div style="min-width:0;flex:1">
        <div class="session-title">${escapeHtml(s.title)}</div>
        <div class="session-meta">${s.message_count || 0} הודעות · ${s.model || ""}</div>
      </div>
      <button class="del-btn" title="מחק">✕</button>
    `;
    item.addEventListener("click", (e) => {
      if (e.target.classList.contains("del-btn")) return;
      selectSession(s.id);
      el.sidebar.classList.remove("open");
    });
    item.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/sessions/${s.id}`, { method: "DELETE" });
      if (state.sessionId === s.id) {
        state.sessionId = null;
        el.messagesList.innerHTML = "";
        el.welcomeScreen.classList.remove("hidden");
      }
      loadSessions();
    });
    el.sessionsList.appendChild(item);
  });
}

async function createNewSession() {
  const res = await fetch("/api/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title: "שיחה חדשה", model: el.modelSelect.value }),
  }).then((r) => r.json());
  state.sessionId = res.session.id;
  el.messagesList.innerHTML = "";
  el.welcomeScreen.classList.remove("hidden");
  await loadSessions();
  el.messageInput.focus();
}

async function selectSession(sessionId) {
  state.sessionId = sessionId;
  const data = await fetch(`/api/sessions/${sessionId}/messages`).then((r) => r.json());
  const msgs = data.messages || [];
  el.messagesList.innerHTML = "";
  if (!msgs.length) {
    el.welcomeScreen.classList.remove("hidden");
  } else {
    el.welcomeScreen.classList.add("hidden");
    msgs.forEach((m) => appendStaticMessage(m));
  }
  await loadSessions();
  scrollToBottom();
}

function appendMediaCard(container, item) {
  const card = document.createElement("div");
  card.className = "media-card";
  card.innerHTML = `
    <img src="${item.url}" alt="${escapeHtml(item.prompt || "Generated Image")}" />
    <div class="media-card-bar">
      <span>🖼️ תמונה שנוצרה</span>
      <a href="${item.url}" download="${escapeHtml(item.filename || "jarvis-image.png")}" class="code-btn" style="text-decoration:none">⬇ הורד תמונה</a>
    </div>
  `;
  container.appendChild(card);
}

function appendExportCard(container, item) {
  const a = document.createElement("a");
  a.className = "export-card";
  a.href = item.url;
  a.download = item.filename || "export.txt";
  a.textContent = `📦 הורד קובץ: ${item.filename}`;
  container.appendChild(a);
}

function attachMessageActions(div, text) {
  const bar = document.createElement("div");
  bar.className = "msg-actions";

  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "msg-act-btn";
  copyBtn.textContent = "📋 העתק";
  copyBtn.addEventListener("click", () => {
    navigator.clipboard.writeText(text);
    showToast("התשובה הועתקה!");
  });

  const speakBtn = document.createElement("button");
  speakBtn.type = "button";
  speakBtn.className = "msg-act-btn";
  speakBtn.textContent = "🔊 הקרא";
  speakBtn.addEventListener("click", () => {
    if (!window.speechSynthesis) return showToast("הדפדפן לא תומך בהקראה קולית");
    speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(text.replace(/[#*`]/g, ""));
    u.lang = /[\u0590-\u05FF]/.test(text) ? "he-IL" : "en-US";
    speechSynthesis.speak(u);
  });

  bar.appendChild(copyBtn);
  bar.appendChild(speakBtn);
  div.appendChild(bar);
}

function appendStaticMessage(msg) {
  const div = document.createElement("div");
  div.className = `msg ${msg.role}`;

  if (msg.role === "model" && msg.meta && msg.meta.thinking) {
    div.appendChild(createThinkingWidget(msg.meta.thinking, false));
  }

  if (msg.role === "model" && msg.meta && Array.isArray(msg.meta.events)) {
    const starts = msg.meta.events.filter((e) => e.type === "tool_start");
    if (starts.length) {
      const act = document.createElement("div");
      act.className = "tool-activity";
      starts.forEach((ev) => {
        const pill = document.createElement("span");
        pill.className = "tool-pill";
        pill.textContent = ev.label || toolLabel(ev.tool, ev.args);
        act.appendChild(pill);
      });
      div.appendChild(act);
    }
  }

  const bubble = document.createElement("div");
  bubble.className = "msg-bubble";
  if (msg.role === "user") {
    const att = msg.meta && msg.meta.attachment ? `📎 ${msg.meta.attachment}\n` : "";
    bubble.textContent = att + msg.content;
  } else {
    bubble.appendChild(renderMarkdown(msg.content));
    if (msg.meta && Array.isArray(msg.meta.media)) {
      msg.meta.media.forEach((m) => appendMediaCard(bubble, m));
    }
    if (msg.meta && Array.isArray(msg.meta.exports)) {
      msg.meta.exports.forEach((ex) => appendExportCard(bubble, ex));
    }
  }
  div.appendChild(bubble);
  if (msg.role === "model" && msg.content) attachMessageActions(div, msg.content);
  el.messagesList.appendChild(div);
}

async function loadMemory() {
  const data = await fetch("/api/memory").then((r) => r.json());
  const facts = data.facts || [];
  el.memoryCount.textContent = facts.length;
  el.memoryList.innerHTML = "";
  if (!facts.length) {
    el.memoryList.innerHTML = `<div class="empty-hint">עדיין אין עובדות שמורות. ספר לי עליך!</div>`;
    return;
  }
  facts.forEach((f) => {
    const card = document.createElement("div");
    card.className = "card-item";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <span class="fact-cat">${escapeHtml(f.category)}</span>
        <div class="card-title">${escapeHtml(f.key)}</div>
        <div class="card-body">${escapeHtml(f.value)}</div>
      </div>
      <button class="del-btn">✕</button>
    `;
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/memory/${encodeURIComponent(f.key)}`, { method: "DELETE" });
      loadMemory();
    });
    el.memoryList.appendChild(card);
  });
}

async function loadTasks() {
  const [tData, rData] = await Promise.all([
    fetch("/api/tasks").then((r) => r.json()),
    fetch("/api/reminders").then((r) => r.json()),
  ]);
  const tasks = tData.tasks || [];
  const reminders = (rData.reminders || []).filter((r) => r.status === "pending");
  el.tasksCount.textContent = tasks.filter((t) => t.status === "pending").length + reminders.length;
  el.tasksList.innerHTML = "";

  reminders.forEach((r) => {
    const card = document.createElement("div");
    card.className = "card-item";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <span class="fact-cat">⏰ תזכורת מתוזמנת</span>
        <div class="card-title">${escapeHtml(r.message)}</div>
        <div class="card-body">${escapeHtml(r.run_at.replace("T", " "))}</div>
      </div>
      <button class="del-btn">✕</button>
    `;
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/reminders/${r.id}`, { method: "DELETE" });
      loadTasks();
    });
    el.tasksList.appendChild(card);
  });

  if (!tasks.length && !reminders.length) {
    el.tasksList.innerHTML = `<div class="empty-hint">אין משימות או תזכורות פתוחות.</div>`;
    return;
  }
  tasks.forEach((t) => {
    const card = document.createElement("div");
    card.className = `card-item ${t.status === "done" ? "task-done" : ""}`;
    card.innerHTML = `
      <label class="task-row">
        <input type="checkbox" ${t.status === "done" ? "checked" : ""} />
        <div style="min-width:0;flex:1">
          <div class="card-title"><span class="prio-dot prio-${t.priority}"></span>${escapeHtml(t.title)}</div>
          ${t.due_date ? `<div class="card-body">📅 ${escapeHtml(t.due_date)}</div>` : ""}
        </div>
      </label>
      <button class="del-btn">✕</button>
    `;
    card.querySelector("input").addEventListener("change", async (e) => {
      await fetch(`/api/tasks/${t.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: e.target.checked ? "done" : "pending" }),
      });
      loadTasks();
    });
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/tasks/${t.id}`, { method: "DELETE" });
      loadTasks();
    });
    el.tasksList.appendChild(card);
  });
}

async function loadNotes() {
  const data = await fetch("/api/notes").then((r) => r.json());
  const notes = data.notes || [];
  el.notesCount.textContent = notes.length;
  el.notesList.innerHTML = "";
  if (!notes.length) {
    el.notesList.innerHTML = `<div class="empty-hint">אין פתקים שמורים עדיין.</div>`;
    return;
  }
  notes.forEach((n) => {
    const card = document.createElement("div");
    card.className = "card-item";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <div class="card-title">${escapeHtml(n.title)}</div>
        <div class="card-body">${escapeHtml(n.content)}</div>
      </div>
      <button class="del-btn">✕</button>
    `;
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/notes/${n.id}`, { method: "DELETE" });
      loadNotes();
    });
    el.notesList.appendChild(card);
  });
}

async function loadWebsites() {
  const data = await fetch("/api/websites").then((r) => r.json());
  const sites = data.sites || [];
  el.sitesCount.textContent = sites.length;
  el.sitesList.innerHTML = "";
  if (!sites.length) {
    el.sitesList.innerHTML = `<div class="empty-hint">עדיין לא נבנו אתרים. בקש מ-Jarvis לבנות לך אתר מעוצב!</div>`;
    return;
  }
  sites.forEach((s) => {
    const card = document.createElement("div");
    card.className = "card-item";
    card.style.cursor = "pointer";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <div class="card-title">🌐 ${escapeHtml(s.slug)}</div>
        <div class="card-body">${escapeHtml(s.url)}</div>
      </div>
      <button class="del-btn" title="מחק אתר">✕</button>
    `;
    card.addEventListener("click", (e) => {
      if (e.target.classList.contains("del-btn")) return;
      openSitePreview(s.slug, s.url);
    });
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/websites/${encodeURIComponent(s.slug)}`, { method: "DELETE" });
      loadWebsites();
    });
    el.sitesList.appendChild(card);
  });
}

function openSitePreview(slug, url) {
  document.getElementById("sitePreviewTitle").textContent = `🎨 ${slug}`;
  document.getElementById("sitePreviewOpenLink").href = url;
  document.getElementById("sitePreviewFrame").src = url;
  document.getElementById("sitePreviewModal").classList.remove("hidden");
}

// --- Streaming Chat ---

async function sendMessage(text) {
  if (state.isStreaming) return;
  const trimmed = (text || "").trim();
  if (!trimmed && !state.attachedFile) return;

  if (!state.sessionId) await createNewSession();

  state.isStreaming = true;
  state.lastUserMessage = trimmed;
  el.sendBtn.disabled = true;
  el.welcomeScreen.classList.add("hidden");

  appendStaticMessage({
    role: "user",
    content: trimmed || "(קובץ מצורף)",
    meta: state.attachedFile ? { attachment: state.attachedFile.name } : null,
  });

  const modelMsg = document.createElement("div");
  modelMsg.className = "msg model";
  const thinkingWidget = createThinkingWidget("", true);
  const thinkingStatusEl = thinkingWidget.querySelector(".thinking-status-text");
  const thinkingBodyEl = thinkingWidget.querySelector(".thinking-body");
  const helmetWrapEl = thinkingWidget.querySelector(".helmet-loader-wrap");
  const shimmerEl = thinkingWidget.querySelector(".thinking-shimmer");
  const toggleThinkingBtn = thinkingWidget.querySelector(".thinking-toggle-btn");

  const activityEl = document.createElement("div");
  activityEl.className = "tool-activity";
  const bubbleEl = document.createElement("div");
  bubbleEl.className = "msg-bubble hidden";
  modelMsg.appendChild(thinkingWidget);
  modelMsg.appendChild(activityEl);
  modelMsg.appendChild(bubbleEl);
  el.messagesList.appendChild(modelMsg);
  scrollToBottom();

  const formData = new FormData();
  formData.append("session_id", state.sessionId);
  formData.append("message", trimmed);
  formData.append("model", el.modelSelect.value);
  formData.append("thinking_level", el.thinkingSelect.value);
  formData.append("mode", state.mode);
  formData.append("enable_web_search", el.webSearchToggle.checked ? "true" : "false");
  if (state.attachedFile) formData.append("file", state.attachedFile);

  el.messageInput.value = "";
  el.messageInput.style.height = "auto";
  clearAttachment();

  let fullText = "";
  let fullThinking = "";
  const mediaList = [];
  const exportList = [];
  let refreshFlags = { sidebars: false, sites: false };
  const startedAt = Date.now();

  function finishThinking() {
    thinkingWidget.classList.remove("is-thinking");
    helmetWrapEl.classList.remove("is-thinking");
    if (shimmerEl) shimmerEl.remove();
    const secs = ((Date.now() - startedAt) / 1000).toFixed(1);
    if (fullThinking.trim()) {
      thinkingStatusEl.textContent = `תהליך חשיבה (${secs} שנ׳)`;
      thinkingBodyEl.classList.add("hidden");
      toggleThinkingBtn.textContent = "הצג חשיבה";
    } else {
      thinkingWidget.remove();
    }
  }

  try {
    const resp = await fetch("/api/chat/stream", { method: "POST", body: formData });
    if (resp.status === 401) {
      el.authScreen.classList.remove("hidden");
      el.appShell.classList.add("hidden");
      return;
    }
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

    const reader = resp.body.getReader();
    const decoder = new TextDecoder("utf-8");
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split("\n\n");
      buffer = parts.pop() || "";

      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith("data:")) continue;
        let ev;
        try { ev = JSON.parse(line.slice(5).trim()); } catch { continue; }

        if (ev.type === "thinking_start") {
          thinkingStatusEl.textContent = "חושב ומעבד...";
        } else if (ev.type === "thinking") {
          fullThinking += ev.text;
          thinkingBodyEl.textContent = fullThinking;
          thinkingBodyEl.scrollTop = thinkingBodyEl.scrollHeight;
        } else if (ev.type === "text") {
          bubbleEl.classList.remove("hidden");
          thinkingStatusEl.textContent = "כותב תשובה...";
          fullText += ev.text;
          bubbleEl.innerHTML = "";
          bubbleEl.appendChild(renderMarkdown(fullText));
          const cursor = document.createElement("span");
          cursor.className = "typing-cursor";
          bubbleEl.appendChild(cursor);
          scrollToBottom();
        } else if (ev.type === "tool_start") {
          const lbl = ev.label || toolLabel(ev.tool, ev.args);
          thinkingStatusEl.textContent = lbl;
          const pill = document.createElement("span");
          pill.className = "tool-pill running";
          pill.dataset.tool = ev.tool;
          pill.textContent = lbl;
          activityEl.appendChild(pill);
          if (["remember_fact", "forget_fact", "add_task", "complete_task", "delete_task", "save_note", "schedule_reminder"].includes(ev.tool)) {
            refreshFlags.sidebars = true;
          }
          if (ev.tool === "create_website") refreshFlags.sites = true;
          scrollToBottom();
        } else if (ev.type === "tool_result") {
          activityEl.querySelectorAll(`.tool-pill.running[data-tool="${ev.tool}"]`).forEach((p) => p.classList.remove("running"));
        } else if (ev.type === "media") {
          mediaList.push(ev);
        } else if (ev.type === "file_export") {
          exportList.push(ev);
        } else if (ev.type === "session_updated") {
          loadSessions();
        } else if (ev.type === "error") {
          finishThinking();
          bubbleEl.classList.remove("hidden");
          bubbleEl.innerHTML = `<span style="color:var(--danger)">${escapeHtml(ev.message)}</span>`;
        } else if (ev.type === "done") {
          finishThinking();
          bubbleEl.classList.remove("hidden");
          activityEl.querySelectorAll(".tool-pill.running").forEach((p) => p.classList.remove("running"));
          bubbleEl.innerHTML = "";
          bubbleEl.appendChild(renderMarkdown(fullText || "(בוצע)"));
          mediaList.forEach((m) => appendMediaCard(bubbleEl, m));
          exportList.forEach((ex) => appendExportCard(bubbleEl, ex));
          if (fullText) attachMessageActions(modelMsg, fullText);
        }
      }
    }
  } catch (err) {
    finishThinking();
    bubbleEl.classList.remove("hidden");
    bubbleEl.innerHTML = `<span style="color:var(--danger)">שגיאה בחיבור: ${escapeHtml(err.message)}</span>`;
  } finally {
    state.isStreaming = false;
    el.sendBtn.disabled = false;
    loadSessions();
    if (refreshFlags.sidebars) { loadMemory(); loadTasks(); loadNotes(); }
    if (refreshFlags.sites) { loadWebsites(); showToast("🎨 אתר חדש פורסם בסטודיו שלך!"); }
    scrollToBottom();
  }
}

function clearAttachment() {
  state.attachedFile = null;
  el.fileInput.value = "";
  el.attachmentPreview.classList.add("hidden");
}

// --- Voice Input (Web Speech API) ---

let recognition = null;
el.voiceBtn.addEventListener("click", () => {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) return showToast("הדפדפן שלך לא תומך בזיהוי קולי (נסה Chrome/Edge)");
  if (recognition) {
    recognition.stop();
    recognition = null;
    el.voiceBtn.classList.remove("recording");
    return;
  }
  recognition = new SpeechRec();
  recognition.lang = "he-IL";
  recognition.interimResults = true;
  el.voiceBtn.classList.add("recording");
  recognition.onresult = (e) => {
    const transcript = Array.from(e.results).map((r) => r[0].transcript).join("");
    el.messageInput.value = transcript;
  };
  recognition.onend = () => {
    el.voiceBtn.classList.remove("recording");
    recognition = null;
  };
  recognition.start();
});

el.quickImgBtn.addEventListener("click", () => {
  el.messageInput.value = "צור לי תמונה של: ";
  el.messageInput.focus();
});

// --- Personal Area Modal ---

const personalModal = document.getElementById("personalModal");
let chosenTheme = "dark";
let chosenAccent = "ironman";

async function openPersonalArea() {
  const data = await fetch("/api/settings").then((r) => r.json());
  const s = data.settings;
  const st = data.stats;
  document.getElementById("setAgentName").value = s.agent_name || "Jarvis";
  document.getElementById("setPersonality").value = s.personality || "direct";
  document.getElementById("setCustomInstructions").value = s.custom_instructions || "";
  document.getElementById("statusGeminiKey").textContent = s.has_gemini_key ? "✓ מפתח אישי מוגדר" : "ברירת מחדל שרת";
  document.getElementById("statusAnthropicKey").textContent = s.has_anthropic_key ? "✓ Claude מחובר" : "לא מוגדר";
  document.getElementById("statusOpenaiKey").textContent = s.has_openai_key ? "✓ OpenAI מחובר" : "לא מוגדר";
  document.getElementById("setGeminiKey").value = "";
  document.getElementById("setAnthropicKey").value = "";
  document.getElementById("setOpenaiKey").value = "";
  document.getElementById("setBriefingEnabled").checked = Boolean(s.daily_briefing_enabled);
  document.getElementById("setBriefingHour").value = s.daily_briefing_hour || "08:00";

  chosenTheme = s.theme_mode || "dark";
  chosenAccent = s.accent_theme || "ironman";
  syncThemeChips();

  document.getElementById("userStatsGrid").innerHTML = `
    <div class="stat-box"><strong>${st.sessions}</strong><span>שיחות</span></div>
    <div class="stat-box"><strong>${st.messages}</strong><span>הודעות</span></div>
    <div class="stat-box"><strong>${st.facts}</strong><span>עובדות בזיכרון</span></div>
    <div class="stat-box"><strong>${st.tasks_done}</strong><span>משימות הושלמו</span></div>
    <div class="stat-box"><strong>${st.tasks_pending}</strong><span>משימות פתוחות</span></div>
    <div class="stat-box"><strong>${st.notes}</strong><span>פתקים</span></div>
  `;
  personalModal.classList.remove("hidden");
}

function syncThemeChips() {
  document.querySelectorAll("[data-theme-choice]").forEach((b) => b.classList.toggle("active", b.dataset.themeChoice === chosenTheme));
  document.querySelectorAll("[data-accent-choice]").forEach((b) => b.classList.toggle("active", b.dataset.accentChoice === chosenAccent));
}

document.querySelectorAll("[data-theme-choice]").forEach((b) => {
  b.addEventListener("click", () => { chosenTheme = b.dataset.themeChoice; syncThemeChips(); applyTheme(chosenTheme, chosenAccent); });
});
document.querySelectorAll("[data-accent-choice]").forEach((b) => {
  b.addEventListener("click", () => { chosenAccent = b.dataset.accentChoice; syncThemeChips(); applyTheme(chosenTheme, chosenAccent); });
});

document.querySelectorAll(".subtab").forEach((t) => {
  t.addEventListener("click", () => {
    document.querySelectorAll(".subtab").forEach((x) => x.classList.remove("active"));
    document.querySelectorAll(".subpanel").forEach((x) => x.classList.remove("active"));
    t.classList.add("active");
    document.getElementById(`sub-${t.dataset.sub}`).classList.add("active");
  });
});

document.getElementById("personalSettingsForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const payload = {
    agent_name: document.getElementById("setAgentName").value.trim() || "Jarvis",
    personality: document.getElementById("setPersonality").value,
    custom_instructions: document.getElementById("setCustomInstructions").value,
    default_model: el.modelSelect.value,
    default_thinking: el.thinkingSelect.value,
    default_mode: state.mode,
    theme_mode: chosenTheme,
    accent_theme: chosenAccent,
    daily_briefing_enabled: document.getElementById("setBriefingEnabled").checked,
    daily_briefing_hour: document.getElementById("setBriefingHour").value,
    gemini_api_key: document.getElementById("setGeminiKey").value.trim(),
    anthropic_api_key: document.getElementById("setAnthropicKey").value.trim(),
    openai_api_key: document.getElementById("setOpenaiKey").value.trim(),
  };
  const res = await fetch("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }).then((r) => r.json());
  applyUserSettings(res.settings, state.user);
  personalModal.classList.add("hidden");
  showToast("✅ ההגדרות האישיות נשמרו!");
});

document.getElementById("clearMemoryBtn").addEventListener("click", async () => {
  if (!confirm("למחוק את כל העובדות השמורות בזיכרון האישי שלך?")) return;
  await fetch("/api/memory", { method: "DELETE" });
  loadMemory();
  showToast("הזיכרון האישי נוקה.");
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await fetch("/api/auth/logout", { method: "POST" });
  personalModal.classList.add("hidden");
  state.user = null;
  state.sessionId = null;
  el.appShell.classList.add("hidden");
  el.authScreen.classList.remove("hidden");
});

document.getElementById("openPersonalAreaBtn").addEventListener("click", openPersonalArea);
document.getElementById("closePersonalBtn").addEventListener("click", () => personalModal.classList.add("hidden"));

// Quick Day/Night Toggle in Topbar
el.themeToggleBtn.addEventListener("click", async () => {
  const next = document.documentElement.getAttribute("data-theme") === "light" ? "dark" : "light";
  const accent = document.documentElement.getAttribute("data-accent") || "ironman";
  applyTheme(next, accent);
  if (state.user) {
    await fetch("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ theme_mode: next }),
    });
  }
});

// Export Chat
document.getElementById("exportChatBtn").addEventListener("click", () => {
  if (!state.sessionId) return showToast("אין שיחה פעילה לייצוא");
  window.open(`/api/sessions/${state.sessionId}/export?fmt=md`, "_blank");
});

// --- Command Palette (Ctrl+K) ---

const cmdModal = document.getElementById("cmdPaletteModal");
const cmdSearch = document.getElementById("cmdSearchInput");
const cmdList = document.getElementById("cmdList");

const COMMANDS = [
  { label: "➕ שיחה חדשה", run: () => createNewSession() },
  { label: "⚙️ פתח אזור אישי והגדרות", run: () => openPersonalArea() },
  { label: "☀️ / 🌙 החלף מצב יום / לילה", run: () => el.themeToggleBtn.click() },
  { label: "📡 פתח חיבורי טלגרם ווואטסאפ", run: () => document.getElementById("openChannelsBtn").click() },
  { label: "🎨 מצב מעצב אתרים", run: () => setActiveMode("designer") },
  { label: "💻 מצב מתכנת בכיר", run: () => setActiveMode("coder") },
  { label: "✨ מצב סטודיו Muse", run: () => setActiveMode("creative") },
  { label: "🔬 מצב מחקר ולימודים", run: () => setActiveMode("research") },
  { label: "⬇️ ייצא שיחה נוכחית ל-Markdown", run: () => document.getElementById("exportChatBtn").click() },
];

function renderCommands(q = "") {
  cmdList.innerHTML = "";
  COMMANDS.filter((c) => c.label.includes(q)).forEach((c) => {
    const btn = document.createElement("button");
    btn.className = "cmd-item";
    btn.textContent = c.label;
    btn.addEventListener("click", () => { cmdModal.classList.add("hidden"); c.run(); });
    cmdList.appendChild(btn);
  });
}

document.getElementById("openCmdPaletteBtn").addEventListener("click", () => {
  cmdSearch.value = "";
  renderCommands();
  cmdModal.classList.remove("hidden");
  cmdSearch.focus();
});
cmdSearch.addEventListener("input", () => renderCommands(cmdSearch.value.trim()));
cmdModal.addEventListener("click", (e) => { if (e.target === cmdModal) cmdModal.classList.add("hidden"); });

window.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    document.getElementById("openCmdPaletteBtn").click();
  } else if (e.key === "Escape") {
    [personalModal, cmdModal, document.getElementById("channelsModal"), document.getElementById("sitePreviewModal")].forEach((m) =>
      m.classList.add("hidden")
    );
  }
});

// --- Channels & Alerts ---

const channelsModal = document.getElementById("channelsModal");
async function refreshChannelsStatus() {
  try {
    const data = await fetch("/api/channels/status").then((r) => r.json());
    const tg = data.telegram || {};
    const wa = data.whatsapp || {};
    const tgB = document.getElementById("tgStatusBadge");
    const waB = document.getElementById("waStatusBadge");
    tgB.textContent = tg.running ? `מחובר (${tg.bot_username || "Bot"})` : tg.error ? "שגיאה" : "לא מחובר";
    tgB.className = `ch-badge ${tg.running ? "ok" : tg.error ? "err" : ""}`;
    waB.textContent = wa.meta_configured || wa.twilio_configured ? "מוגדר" : "Webhook מוכן";
    waB.className = `ch-badge ${wa.meta_configured || wa.twilio_configured ? "ok" : ""}`;
    document.getElementById("channelsDot").classList.toggle("online", Boolean(tg.running || wa.meta_configured || wa.twilio_configured));
  } catch {}
}

document.getElementById("openChannelsBtn").addEventListener("click", () => { refreshChannelsStatus(); channelsModal.classList.remove("hidden"); });
document.getElementById("closeChannelsBtn").addEventListener("click", () => channelsModal.classList.add("hidden"));
document.getElementById("closeSitePreviewBtn").addEventListener("click", () => document.getElementById("sitePreviewModal").classList.add("hidden"));

document.getElementById("tgConfigForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const res = await fetch("/api/channels/telegram", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      bot_token: document.getElementById("tgTokenInput").value.trim(),
      allowed_users: document.getElementById("tgAllowedInput").value.trim(),
    }),
  }).then((r) => r.json());
  await refreshChannelsStatus();
  showToast(res.telegram && res.telegram.running ? `✅ טלגרם מחובר (${res.telegram.bot_username})!` : "עודכן.");
});

document.getElementById("waConfigForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await fetch("/api/channels/whatsapp", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      twilio_account_sid: document.getElementById("waTwilioSid").value.trim(),
      twilio_auth_token: document.getElementById("waTwilioToken").value.trim(),
      access_token: document.getElementById("waMetaToken").value.trim(),
      phone_number_id: document.getElementById("waMetaPhoneId").value.trim(),
      allowed_numbers: document.getElementById("waAllowedNums").value.trim(),
    }),
  });
  await refreshChannelsStatus();
  showToast("✅ הגדרות וואטסאפ נשמרו!");
});

// --- Standard UI Listeners ---

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".sidebar-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`panel-${btn.dataset.tab}`).classList.add("active");
  });
});

document.querySelectorAll(".mode-pill").forEach((p) => {
  p.addEventListener("click", () => setActiveMode(p.dataset.mode));
});

el.newChatBtn.addEventListener("click", createNewSession);
el.toggleSidebarBtn.addEventListener("click", () => el.sidebar.classList.toggle("open"));
el.chatForm.addEventListener("submit", (e) => { e.preventDefault(); sendMessage(el.messageInput.value); });
el.messageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(el.messageInput.value); }
});
el.messageInput.addEventListener("input", () => {
  el.messageInput.style.height = "auto";
  el.messageInput.style.height = Math.min(el.messageInput.scrollHeight, 180) + "px";
});
el.fileInput.addEventListener("change", () => {
  const f = el.fileInput.files[0];
  if (!f) return;
  state.attachedFile = f;
  el.attachmentName.textContent = `📎 ${f.name}`;
  el.attachmentPreview.classList.remove("hidden");
});
el.removeAttachmentBtn.addEventListener("click", clearAttachment);
document.querySelectorAll(".starter-card").forEach((c) => c.addEventListener("click", () => sendMessage(c.dataset.prompt)));

document.getElementById("addFactForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await fetch("/api/memory", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      key: document.getElementById("factKey").value.trim(),
      value: document.getElementById("factValue").value.trim(),
      category: document.getElementById("factCategory").value,
    }),
  });
  e.target.reset();
  loadMemory();
});

document.getElementById("addTaskForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: document.getElementById("taskTitle").value.trim(),
      priority: document.getElementById("taskPriority").value,
      due_date: document.getElementById("taskDue").value.trim(),
    }),
  });
  e.target.reset();
  loadTasks();
});

document.getElementById("addNoteForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  await fetch("/api/notes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: document.getElementById("noteTitle").value.trim(),
      content: document.getElementById("noteContent").value.trim(),
    }),
  });
  e.target.reset();
  loadNotes();
});

// Poll due reminder alerts every 15s when logged in
setInterval(async () => {
  if (!state.user) return;
  try {
    const data = await fetch("/api/alerts").then((r) => r.json());
    (data.alerts || []).forEach((a) => showToast(`⏰ תזכורת: ${a.message}`));
  } catch {}
}, 15000);

bootstrap();
