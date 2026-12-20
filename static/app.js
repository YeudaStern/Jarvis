const state = {
  sessionId: null,
  isStreaming: false,
  attachedFile: null,
};

const el = {
  sidebar: document.getElementById("sidebar"),
  toggleSidebarBtn: document.getElementById("toggleSidebarBtn"),
  agentNameTitle: document.getElementById("agentNameTitle"),
  welcomeAgentName: document.getElementById("welcomeAgentName"),
  newChatBtn: document.getElementById("newChatBtn"),
  modelSelect: document.getElementById("modelSelect"),
  thinkingSelect: document.getElementById("thinkingSelect"),
  webSearchToggle: document.getElementById("webSearchToggle"),
  codeExecToggle: document.getElementById("codeExecToggle"),
  messagesViewport: document.getElementById("messagesViewport"),
  welcomeScreen: document.getElementById("welcomeScreen"),
  messagesList: document.getElementById("messagesList"),
  chatForm: document.getElementById("chatForm"),
  messageInput: document.getElementById("messageInput"),
  sendBtn: document.getElementById("sendBtn"),
  fileInput: document.getElementById("fileInput"),
  attachmentPreview: document.getElementById("attachmentPreview"),
  attachmentName: document.getElementById("attachmentName"),
  removeAttachmentBtn: document.getElementById("removeAttachmentBtn"),
  sessionsList: document.getElementById("sessionsList"),
  memoryList: document.getElementById("memoryList"),
  tasksList: document.getElementById("tasksList"),
  notesList: document.getElementById("notesList"),
  memoryCount: document.getElementById("memoryCount"),
  tasksCount: document.getElementById("tasksCount"),
  notesCount: document.getElementById("notesCount"),
};

// Configure Marked.js
if (window.marked) {
  marked.setOptions({ breaks: true, gfm: true });
}

function renderMarkdown(text) {
  if (!window.marked) return escapeHtml(text).replace(/\n/g, "<br>");
  const html = marked.parse(text || "");
  const wrapper = document.createElement("div");
  wrapper.innerHTML = html;
  wrapper.querySelectorAll("pre code").forEach((block) => {
    if (window.hljs) hljs.highlightElement(block);
    const pre = block.parentElement;
    if (pre && !pre.querySelector(".copy-code-btn")) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "copy-code-btn";
      btn.textContent = "העתק";
      btn.addEventListener("click", () => {
        navigator.clipboard.writeText(block.innerText);
        btn.textContent = "הועתק ✓";
        setTimeout(() => (btn.textContent = "העתק"), 1400);
      });
      pre.appendChild(btn);
    }
  });
  return wrapper;
}

function escapeHtml(str) {
  return (str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function scrollToBottom() {
  el.messagesViewport.scrollTop = el.messagesViewport.scrollHeight;
}

const TOOL_LABELS = {
  google_search: "🌐 חיפוש בגוגל",
  url_context: "🔗 קריאת קישור",
  code_execution: "🐍 הרצת קוד",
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
  delete_note: "🗑️ מחיקת פתק",
  get_current_datetime: "🕒 בדיקת שעה ותאריך",
  calculate: "🧮 חישוב",
  web_search: "🌐 חיפוש באינטרנט",
  fetch_webpage: "🌐 טעינת דף אינטרנט",
  schedule_reminder: "⏰ קביעת תזכורת",
  list_reminders: "⏰ בדיקת תזכורות",
  list_workspace_files: "📁 קבצי Workspace",
  read_workspace_file: "📄 קריאת קובץ",
  write_workspace_file: "💾 כתיבת קובץ",
  create_website: "🎨 בונה אתר מעוצב",
  list_websites: "🌐 רשימת אתרים",
};

function toolLabel(name, args) {
  const base = TOOL_LABELS[name] || `🛠️ ${name}`;
  if (args && args.query) return `${base}: ${args.query}`;
  if (args && args.key) return `${base}: ${args.key}`;
  if (args && args.title) return `${base}: ${args.title}`;
  if (args && args.expression) return `${base}: ${args.expression}`;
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
      <path d="M18.5 34L25 38.5L26.5 44H37.5L39 38.5L45.5 34" stroke="#78350f" stroke-width="1.4" opacity="0.7"/>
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
    <div class="helmet-loader-wrap ${isLive ? "is-thinking" : ""}">
      ${createHelmetSVG()}
    </div>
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

// --- API Loaders ---

async function initApp() {
  const cfg = await fetch("/api/config").then((r) => r.json());
  el.agentNameTitle.textContent = cfg.agent_name;
  el.welcomeAgentName.textContent = cfg.agent_name;
  document.title = `${cfg.agent_name} · Personal AI Agent`;

  el.modelSelect.innerHTML = "";
  cfg.models.forEach((m) => {
    const opt = document.createElement("option");
    opt.value = m.id;
    opt.textContent = `${m.name} (${m.badge})`;
    if (m.id === cfg.default_model) opt.selected = true;
    el.modelSelect.appendChild(opt);
  });
  el.thinkingSelect.value = cfg.default_thinking_level || "low";

  await Promise.all([loadSessions(), loadMemory(), loadTasks(), loadNotes()]);
}

async function loadSessions() {
  const data = await fetch("/api/sessions").then((r) => r.json());
  const sessions = data.sessions || [];
  el.sessionsList.innerHTML = "";

  if (!sessions.length) {
    el.sessionsList.innerHTML = `<div class="empty-hint">אין עדיין שיחות. התחל לשוחח עם Nova!</div>`;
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
      <button class="del-btn" title="מחק שיחה">✕</button>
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
        pill.textContent = toolLabel(ev.tool, ev.args);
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
  }
  div.appendChild(bubble);
  el.messagesList.appendChild(div);
}

// --- Memory, Tasks, Notes ---

async function loadMemory() {
  const data = await fetch("/api/memory").then((r) => r.json());
  const facts = data.facts || [];
  el.memoryCount.textContent = facts.length;
  el.memoryList.innerHTML = "";

  if (!facts.length) {
    el.memoryList.innerHTML = `<div class="empty-hint">עדיין אין עובדות שמורות. ספר ל-Nova עליך והוא יזכור אוטומטית!</div>`;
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
      <button class="del-btn" title="מחק">✕</button>
    `;
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/memory/${encodeURIComponent(f.key)}`, { method: "DELETE" });
      loadMemory();
    });
    el.memoryList.appendChild(card);
  });
}

async function loadTasks() {
  const data = await fetch("/api/tasks").then((r) => r.json());
  const tasks = data.tasks || [];
  const pendingCount = tasks.filter((t) => t.status === "pending").length;
  el.tasksCount.textContent = pendingCount;
  el.tasksList.innerHTML = "";

  if (!tasks.length) {
    el.tasksList.innerHTML = `<div class="empty-hint">אין משימות פתוחות. בקש מ-Nova להוסיף משימה או הוסף למעלה.</div>`;
    return;
  }

  tasks.forEach((t) => {
    const card = document.createElement("div");
    card.className = `card-item ${t.status === "done" ? "task-done" : ""}`;
    card.innerHTML = `
      <label class="task-row">
        <input type="checkbox" ${t.status === "done" ? "checked" : ""} />
        <div style="min-width:0;flex:1">
          <div class="card-title">
            <span class="prio-dot prio-${t.priority}"></span>${escapeHtml(t.title)}
          </div>
          ${t.due_date ? `<div class="card-body">📅 ${escapeHtml(t.due_date)}</div>` : ""}
        </div>
      </label>
      <button class="del-btn" title="מחק">✕</button>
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
      <button class="del-btn" title="מחק">✕</button>
    `;
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/notes/${n.id}`, { method: "DELETE" });
      loadNotes();
    });
    el.notesList.appendChild(card);
  });
}

// --- Streaming Chat ---

async function sendMessage(text) {
  if (state.isStreaming) return;
  const trimmed = (text || "").trim();
  if (!trimmed && !state.attachedFile) return;

  if (!state.sessionId) {
    await createNewSession();
  }

  state.isStreaming = true;
  el.sendBtn.disabled = true;
  el.welcomeScreen.classList.add("hidden");

  // Render user bubble
  appendStaticMessage({
    role: "user",
    content: trimmed || "(קובץ מצורף)",
    meta: state.attachedFile ? { attachment: state.attachedFile.name } : null,
  });

  // Prepare model bubble with Iron Man / Jarvis color-shifting thinking loader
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
  formData.append("enable_web_search", el.webSearchToggle.checked ? "true" : "false");
  formData.append("enable_code_execution", el.codeExecToggle.checked ? "true" : "false");
  if (state.attachedFile) {
    formData.append("file", state.attachedFile);
  }

  // Clear input & attachment
  el.messageInput.value = "";
  el.messageInput.style.height = "auto";
  clearAttachment();

  let fullText = "";
  let fullThinking = "";
  let shouldRefreshSidebars = false;
  const startedAt = Date.now();

  function finishThinkingAnimation() {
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
    const resp = await fetch("/api/chat/stream", {
      method: "POST",
      body: formData,
    });

    if (!resp.ok) {
      throw new Error(`HTTP ${resp.status}`);
    }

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
        const jsonStr = line.slice(5).trim();
        if (!jsonStr) continue;

        let ev;
        try {
          ev = JSON.parse(jsonStr);
        } catch {
          continue;
        }

        if (ev.type === "thinking_start") {
          thinkingStatusEl.textContent = "חושב ומעבד...";
          scrollToBottom();
        } else if (ev.type === "thinking") {
          fullThinking += ev.text;
          thinkingBodyEl.textContent = fullThinking;
          thinkingBodyEl.scrollTop = thinkingBodyEl.scrollHeight;
          scrollToBottom();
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
          if (
            ["remember_fact", "forget_fact", "add_task", "complete_task", "delete_task", "save_note", "delete_note"].includes(
              ev.tool
            )
          ) {
            shouldRefreshSidebars = true;
          }
          scrollToBottom();
        } else if (ev.type === "tool_info" && ev.queries) {
          const pill = document.createElement("span");
          pill.className = "tool-pill";
          pill.textContent = `🔎 ${ev.queries.join(" · ")}`;
          activityEl.appendChild(pill);
        } else if (ev.type === "tool_result") {
          activityEl.querySelectorAll(`.tool-pill.running[data-tool="${ev.tool}"]`).forEach((p) => {
            p.classList.remove("running");
          });
        } else if (ev.type === "session_updated") {
          loadSessions();
        } else if (ev.type === "error") {
          finishThinkingAnimation();
          bubbleEl.classList.remove("hidden");
          bubbleEl.innerHTML = `<span style="color:var(--danger)">${escapeHtml(ev.message)}</span>`;
        } else if (ev.type === "done") {
          finishThinkingAnimation();
          bubbleEl.classList.remove("hidden");
          activityEl.querySelectorAll(".tool-pill.running").forEach((p) => p.classList.remove("running"));
          bubbleEl.innerHTML = "";
          bubbleEl.appendChild(renderMarkdown(fullText || "(ללא תגובה)"));
        }
      }
    }
  } catch (err) {
    bubbleEl.innerHTML = `<span style="color:var(--danger)">שגיאה בחיבור לשרת: ${escapeHtml(err.message)}</span>`;
  } finally {
    state.isStreaming = false;
    el.sendBtn.disabled = false;
    loadSessions();
    if (shouldRefreshSidebars) {
      loadMemory();
      loadTasks();
      loadNotes();
    }
    scrollToBottom();
  }
}

function clearAttachment() {
  state.attachedFile = null;
  el.fileInput.value = "";
  el.attachmentPreview.classList.add("hidden");
}

// --- Event Listeners ---

document.querySelectorAll(".tab-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((b) => b.classList.remove("active"));
    document.querySelectorAll(".sidebar-panel").forEach((p) => p.classList.remove("active"));
    btn.classList.add("active");
    document.getElementById(`panel-${btn.dataset.tab}`).classList.add("active");
  });
});

el.newChatBtn.addEventListener("click", createNewSession);
el.toggleSidebarBtn.addEventListener("click", () => el.sidebar.classList.toggle("open"));

el.chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendMessage(el.messageInput.value);
});

el.messageInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage(el.messageInput.value);
  }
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

document.querySelectorAll(".starter-card").forEach((card) => {
  card.addEventListener("click", () => sendMessage(card.dataset.prompt));
});

// Quick Add Forms
document.getElementById("addFactForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const key = document.getElementById("factKey").value.trim();
  const value = document.getElementById("factValue").value.trim();
  const category = document.getElementById("factCategory").value;
  if (!key || !value) return;
  await fetch("/api/memory", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ key, value, category }),
  });
  e.target.reset();
  loadMemory();
});

document.getElementById("addTaskForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = document.getElementById("taskTitle").value.trim();
  const priority = document.getElementById("taskPriority").value;
  const due_date = document.getElementById("taskDue").value.trim();
  if (!title) return;
  await fetch("/api/tasks", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, priority, due_date }),
  });
  e.target.reset();
  loadTasks();
});

document.getElementById("addNoteForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = document.getElementById("noteTitle").value.trim();
  const content = document.getElementById("noteContent").value.trim();
  if (!title || !content) return;
  await fetch("/api/notes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, content }),
  });
  e.target.reset();
  loadNotes();
});

// --- Channels & Proactive Alerts ---

const channelsModal = document.getElementById("channelsModal");
const channelsDot = document.getElementById("channelsDot");
const tgStatusBadge = document.getElementById("tgStatusBadge");
const waStatusBadge = document.getElementById("waStatusBadge");
const toastContainer = document.getElementById("toastContainer");

function showToast(msg) {
  const div = document.createElement("div");
  div.className = "toast";
  div.textContent = msg;
  toastContainer.appendChild(div);
  setTimeout(() => div.remove(), 6500);
}

async function refreshChannelsStatus() {
  try {
    const data = await fetch("/api/channels/status").then((r) => r.json());
    const tg = data.telegram || {};
    const wa = data.whatsapp || {};

    if (tg.running) {
      tgStatusBadge.textContent = `מחובר (${tg.bot_username || "Bot"})`;
      tgStatusBadge.className = "ch-badge ok";
    } else if (tg.error) {
      tgStatusBadge.textContent = "שגיאה בטוקן";
      tgStatusBadge.className = "ch-badge err";
    } else {
      tgStatusBadge.textContent = "לא מחובר";
      tgStatusBadge.className = "ch-badge";
    }

    if (wa.meta_configured || wa.twilio_configured) {
      const mode = wa.twilio_configured ? "Twilio" : "Meta Cloud";
      waStatusBadge.textContent = `מוגדר (${mode})`;
      waStatusBadge.className = "ch-badge ok";
    } else {
      waStatusBadge.textContent = "Webhook מוכן";
      waStatusBadge.className = "ch-badge";
    }

    channelsDot.classList.toggle("online", Boolean(tg.running || wa.meta_configured || wa.twilio_configured));
  } catch {}
}

document.getElementById("openChannelsBtn").addEventListener("click", () => {
  refreshChannelsStatus();
  channelsModal.classList.remove("hidden");
});

document.getElementById("closeChannelsBtn").addEventListener("click", () => {
  channelsModal.classList.add("hidden");
});

channelsModal.addEventListener("click", (e) => {
  if (e.target === channelsModal) channelsModal.classList.add("hidden");
});

document.getElementById("tgConfigForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const bot_token = document.getElementById("tgTokenInput").value.trim();
  const allowed_users = document.getElementById("tgAllowedInput").value.trim();
  const res = await fetch("/api/channels/telegram", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ bot_token, allowed_users }),
  }).then((r) => r.json());
  await refreshChannelsStatus();
  if (res.telegram && res.telegram.running) {
    showToast(`✅ טלגרם חובר בהצלחה (${res.telegram.bot_username})!`);
  } else if (res.telegram && res.telegram.error) {
    showToast(`❌ שגיאה בחיבור טלגרם: ${res.telegram.error}`);
  } else {
    showToast("טלגרם כובה.");
  }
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

// Poll due reminder alerts every 15s
setInterval(async () => {
  try {
    const data = await fetch("/api/alerts").then((r) => r.json());
    (data.alerts || []).forEach((a) => showToast(`⏰ תזכורת: ${a.message}`));
  } catch {}
}, 15000);

initApp();
refreshChannelsStatus();
