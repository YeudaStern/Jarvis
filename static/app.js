// Automatic persistent auth header + cookies on all API calls
const _nativeFetch = window.fetch.bind(window);
window.fetch = (input, init = {}) => {
  const url = typeof input === "string" ? input : input.url;
  if (url && url.startsWith("/api/")) {
    const token = localStorage.getItem("jarvis_auth_token");
    const headers = new Headers(init.headers || {});
    if (token && !headers.has("Authorization")) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    return _nativeFetch(input, { ...init, credentials: "include", headers });
  }
  return _nativeFetch(input, init);
};

// Password visibility eye toggle
document.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-toggle-pw]");
  if (!btn) return;
  const inp = document.getElementById(btn.dataset.togglePw);
  if (!inp) return;
  const show = inp.type === "password";
  inp.type = show ? "text" : "password";
  btn.textContent = show ? "🙈" : "👁️";
});

const DEFAULT_TABS = [
  { id: "chat", label: "Main chat", icon: "ico-tab-chat", activeIcon: "ico-tab-chat-fill" },
  { id: "feed", label: "Feed", icon: "ico-tab-feed", activeIcon: "ico-tab-feed" },
  { id: "ideas", label: "Ideas", icon: "ico-tab-ideas", activeIcon: "ico-tab-ideas" },
  { id: "goals", label: "Goals", icon: "ico-tab-goals", activeIcon: "ico-tab-goals" },
  { id: "library", label: "Library", icon: "ico-tab-library", activeIcon: "ico-tab-library" },
];

function loadSavedTabOrder() {
  try {
    const raw = JSON.parse(localStorage.getItem("jarvis_tab_order") || "null");
    if (Array.isArray(raw) && raw.length === DEFAULT_TABS.length) {
      const valid = raw.every((id) => DEFAULT_TABS.some((t) => t.id === id));
      if (valid) return raw;
    }
  } catch {}
  return DEFAULT_TABS.map((t) => t.id);
}

const state = {
  user: null,
  settings: null,
  stats: null,
  models: [],
  sessionId: null,
  activeTab: "chat",
  tabOrder: loadSavedTabOrder(),
  activeSpace: null,
  taskFilter: "all",
  mode: "assistant",
  avatarHero: "jarvis",
  authMode: "login",
  isStreaming: false,
  abortController: null,
  replyToText: "",
  activeActionMsg: null,
  attachedFile: null,
  // Cached collections for instant drawer search
  sessions: [],
  spaces: [],
  sites: [],
  tasks: [],
  reminders: [],
  notes: [],
  facts: [],
  ideas: [],
  feedItems: [],
};

const THINKING_OPTIONS = [
  { id: "minimal", label: "מהיר", icon: "⚡", desc: "תשובות מיידיות" },
  { id: "low", label: "מאוזן", icon: "✦", desc: "איזון מהירות וחוכמה" },
  { id: "medium", label: "עמוק", icon: "🧠", desc: "ניתוח מעמיק" },
  { id: "high", label: "מקסימלי", icon: "🔥", desc: "חשיבה מקסימלית" },
];

const MODE_OPTIONS = [
  { id: "assistant", label: "✦ עוזר אישי" },
  { id: "coder", label: "💻 מתכנת בכיר" },
  { id: "designer", label: "🎨 מעצב אתרים" },
  { id: "research", label: "🔬 מחקר ולימודים" },
  { id: "creative", label: "✨ סטודיו Muse" },
];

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

  navDrawer: document.getElementById("navDrawer"),
  drawerBackdrop: document.getElementById("drawerBackdrop"),
  drawerTabsList: document.getElementById("drawerTabsList"),
  drawerSpacesList: document.getElementById("drawerSpacesList"),
  drawerSearchInput: document.getElementById("drawerSearchInput"),
  drawerSearchResults: document.getElementById("drawerSearchResults"),
  drawerMainSections: document.getElementById("drawerMainSections"),
  bottomNav: document.getElementById("bottomNav"),

  burgerBtn: document.getElementById("burgerBtn"),
  topSettingsBtn: document.getElementById("topSettingsBtn"),
  topHelmetBtn: document.getElementById("topHelmetBtn"),
  topHelmetStage: document.getElementById("topHelmetStage"),
  centerAvatarImg: document.getElementById("centerAvatarImg"),
  centerAvatarName: document.getElementById("centerAvatarName"),
  centerThinkingBadge: document.getElementById("centerThinkingBadge"),
  agentNameTitle: document.getElementById("agentNameTitle"),
  welcomeAgentName: document.getElementById("welcomeAgentName"),
  welcomeUserName: document.getElementById("welcomeUserName"),

  spaceBanner: document.getElementById("spaceBanner"),
  spaceBannerIcon: document.getElementById("spaceBannerIcon"),
  spaceBannerName: document.getElementById("spaceBannerName"),
  exitSpaceBtn: document.getElementById("exitSpaceBtn"),

  popoverBackdrop: document.getElementById("popoverBackdrop"),
  helmetPopover: document.getElementById("helmetPopover"),
  composerPlusPopover: document.getElementById("composerPlusPopover"),
  composerPlusBtn: document.getElementById("composerPlusBtn"),
  plusModelSummary: document.getElementById("plusModelSummary"),

  modelSelect: document.getElementById("modelSelect"),
  thinkingSelect: document.getElementById("thinkingSelect"),
  modelOptionsList: document.getElementById("modelOptionsList"),
  thinkingOptionsList: document.getElementById("thinkingOptionsList"),
  modeOptionsList: document.getElementById("modeOptionsList"),
  webSearchToggle: document.getElementById("webSearchToggle"),

  messagesViewport: document.getElementById("messagesViewport"),
  welcomeScreen: document.getElementById("welcomeScreen"),
  messagesList: document.getElementById("messagesList"),
  scrollBottomBtn: document.getElementById("scrollBottomBtn"),

  replyPreview: document.getElementById("replyPreview"),
  replyPreviewText: document.getElementById("replyPreviewText"),
  cancelReplyBtn: document.getElementById("cancelReplyBtn"),
  attachmentPreview: document.getElementById("attachmentPreview"),
  attachmentName: document.getElementById("attachmentName"),
  removeAttachmentBtn: document.getElementById("removeAttachmentBtn"),

  chatForm: document.getElementById("chatForm"),
  messageInput: document.getElementById("messageInput"),
  sendBtn: document.getElementById("sendBtn"),
  fileInput: document.getElementById("fileInput"),
  voiceBtn: document.getElementById("voiceBtn"),

  sessionsList: document.getElementById("sessionsList"),
  memoryList: document.getElementById("memoryList"),
  tasksList: document.getElementById("tasksList"),
  notesList: document.getElementById("notesList"),
  sitesList: document.getElementById("sitesList"),
  ideasList: document.getElementById("ideasList"),
  feedList: document.getElementById("feedList"),
  feedPromptInput: document.getElementById("feedPromptInput"),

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
  setTimeout(() => div.remove(), 3600);
}

function scrollToBottom(smooth = false) {
  el.messagesViewport.scrollTo({
    top: el.messagesViewport.scrollHeight,
    behavior: smooth ? "smooth" : "auto",
  });
}

function syncScrollBottomBtn() {
  const vp = el.messagesViewport;
  const distFromBottom = vp.scrollHeight - vp.scrollTop - vp.clientHeight;
  el.scrollBottomBtn.classList.toggle("hidden", distFromBottom < 120);
}

el.messagesViewport.addEventListener("scroll", syncScrollBottomBtn, { passive: true });
el.scrollBottomBtn.addEventListener("click", () => scrollToBottom(true));

// Global click-shield to prevent mobile ghost-clicks after closing backdrops
let ignoreClicksUntil = 0;
function armClickShield(ms = 300) {
  ignoreClicksUntil = Date.now() + ms;
}
document.addEventListener("click", (e) => {
  if (Date.now() < ignoreClicksUntil) {
    e.preventDefault();
    e.stopPropagation();
    e.stopImmediatePropagation();
  }
}, true);

// Keep appShell sized cleanly when mobile virtual keyboard opens
if (window.visualViewport) {
  const syncViewport = () => {
    const vv = window.visualViewport;
    if (el.appShell) el.appShell.style.height = `${vv.height}px`;
  };
  window.visualViewport.addEventListener("resize", syncViewport);
}

// --- Tabs, Bottom Nav & Long-Press Reorderable Drawer ---

function getOrderedTabs() {
  return state.tabOrder
    .map((id) => DEFAULT_TABS.find((t) => t.id === id))
    .filter(Boolean);
}

function switchTab(tabId) {
  if (!DEFAULT_TABS.some((t) => t.id === tabId)) tabId = "chat";
  state.activeTab = tabId;
  document.querySelectorAll(".tab-view").forEach((v) => v.classList.remove("active"));
  const target = document.getElementById(`view-${tabId}`);
  if (target) target.classList.add("active");
  renderNavigation();
  closeDrawer();
  if (tabId === "chat") syncScrollBottomBtn();
}

function renderNavigation() {
  const tabs = getOrderedTabs();
  const pendingTasksCount =
    state.tasks.filter((t) => t.status === "pending").length +
    state.reminders.filter((r) => r.status === "pending").length;

  // 1. Bottom 5-Icon Navigation Bar
  el.bottomNav.innerHTML = "";
  tabs.forEach((tab) => {
    const isActive = state.activeTab === tab.id;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `bottom-nav-btn ${isActive ? "active" : ""}`;
    btn.dataset.tab = tab.id;
    btn.title = tab.label;
    btn.setAttribute("aria-label", tab.label);
    const ico = isActive ? tab.activeIcon : tab.icon;
    btn.innerHTML = `
      <svg><use href="#${ico}"/></svg>
      ${tab.id === "goals" && pendingTasksCount > 0 ? `<span class="bottom-nav-badge">${pendingTasksCount}</span>` : ""}
    `;
    btn.addEventListener("click", () => switchTab(tab.id));
    el.bottomNav.appendChild(btn);
  });

  // 2. Drawer TABS List (with Long-Press / Drag Reorder)
  el.drawerTabsList.innerHTML = "";
  tabs.forEach((tab) => {
    const isActive = state.activeTab === tab.id && !state.activeSpace;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `drawer-item ${isActive ? "active" : ""}`;
    btn.dataset.tabId = tab.id;
    const ico = isActive ? tab.activeIcon : tab.icon;
    btn.innerHTML = `
      <span class="drawer-ico"><svg><use href="#${ico}"/></svg></span>
      <span class="drawer-item-text">${tab.label}</span>
    `;
    wireTabReorderAndClick(btn, tab.id);
    el.drawerTabsList.appendChild(btn);
  });
}

// Long-press / drag-to-reorder tabs (works on both touch and mouse)
function wireTabReorderAndClick(btn, tabId) {
  let pressTimer = null;
  let isDragging = false;
  let startY = 0;

  const endDrag = () => {
    clearTimeout(pressTimer);
    if (!isDragging) return;
    isDragging = false;
    btn.classList.remove("dragging");
    document.querySelectorAll(".drawer-item.drag-over").forEach((x) => x.classList.remove("drag-over"));
    const newOrder = Array.from(el.drawerTabsList.querySelectorAll("[data-tab-id]")).map((n) => n.dataset.tabId);
    if (newOrder.length === DEFAULT_TABS.length) {
      state.tabOrder = newOrder;
      localStorage.setItem("jarvis_tab_order", JSON.stringify(newOrder));
      renderNavigation();
      showToast("סדר הלשוניות עודכן ✓");
    }
  };

  btn.addEventListener("pointerdown", (e) => {
    if (e.button && e.button !== 0) return;
    startY = e.clientY;
    pressTimer = setTimeout(() => {
      isDragging = true;
      btn.classList.add("dragging");
      if (navigator.vibrate) navigator.vibrate(18);
      btn.setPointerCapture?.(e.pointerId);
    }, 280);
  });

  btn.addEventListener("pointermove", (e) => {
    if (!isDragging) {
      if (Math.abs(e.clientY - startY) > 10) clearTimeout(pressTimer);
      return;
    }
    e.preventDefault();
    const siblings = Array.from(el.drawerTabsList.querySelectorAll("[data-tab-id]")).filter((n) => n !== btn);
    for (const sib of siblings) {
      const rect = sib.getBoundingClientRect();
      const mid = rect.top + rect.height / 2;
      if (e.clientY < mid) {
        el.drawerTabsList.insertBefore(btn, sib);
        return;
      }
    }
    el.drawerTabsList.appendChild(btn);
  });

  btn.addEventListener("pointerup", () => {
    clearTimeout(pressTimer);
    if (isDragging) {
      endDrag();
    } else {
      if (tabId === "chat") exitSpace(false);
      switchTab(tabId);
    }
  });
  btn.addEventListener("pointercancel", endDrag);
}

// --- Left Burger Drawer Open / Close + Edge Swipe ---

function openDrawer() {
  closeAllPopovers();
  el.navDrawer.classList.add("open");
  el.drawerBackdrop.classList.remove("hidden");
  el.appShell.classList.add("drawer-is-open");
}

function closeDrawer() {
  el.navDrawer.classList.remove("open");
  el.drawerBackdrop.classList.add("hidden");
  el.appShell.classList.remove("drawer-is-open");
}

el.burgerBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  if (el.navDrawer.classList.contains("open")) closeDrawer();
  else openDrawer();
});

el.drawerBackdrop.addEventListener("click", (e) => {
  e.preventDefault();
  e.stopPropagation();
  closeDrawer();
  armClickShield();
});

// Swipe from left edge to open drawer; swipe left to close
let edgeStartX = 0, edgeStartY = 0, edgeSwiping = false;
document.addEventListener("touchstart", (e) => {
  if (!e.touches.length) return;
  edgeStartX = e.touches[0].clientX;
  edgeStartY = e.touches[0].clientY;
  edgeSwiping = edgeStartX <= 34 || el.navDrawer.classList.contains("open");
}, { passive: true });

document.addEventListener("touchend", (e) => {
  if (!edgeSwiping || !e.changedTouches.length) return;
  edgeSwiping = false;
  const dx = e.changedTouches[0].clientX - edgeStartX;
  const dy = Math.abs(e.changedTouches[0].clientY - edgeStartY);
  if (dy > 70) return;
  if (!el.navDrawer.classList.contains("open") && edgeStartX <= 34 && dx > 55) {
    openDrawer();
  } else if (el.navDrawer.classList.contains("open") && dx < -55) {
    closeDrawer();
  }
}, { passive: true });

// --- Drawer Search ---
el.drawerSearchInput.addEventListener("input", () => {
  const q = el.drawerSearchInput.value.trim().toLowerCase();
  if (!q) {
    el.drawerSearchResults.classList.add("hidden");
    el.drawerMainSections.classList.remove("hidden");
    return;
  }
  el.drawerMainSections.classList.add("hidden");
  el.drawerSearchResults.classList.remove("hidden");
  el.drawerSearchResults.innerHTML = "";

  const hits = [];
  state.spaces.forEach((s) => {
    if ((s.name || "").toLowerCase().includes(q)) {
      hits.push({ tag: "Space", title: `${s.icon || "✨"} ${s.name}`, run: () => openSpace(s) });
    }
  });
  state.sessions.forEach((s) => {
    if ((s.title || "").toLowerCase().includes(q)) {
      hits.push({ tag: "שיחה", title: s.title, run: () => { exitSpace(false); switchTab("chat"); selectSession(s.id); } });
    }
  });
  state.tasks.forEach((t) => {
    if ((t.title || "").toLowerCase().includes(q)) {
      hits.push({ tag: "משימה", title: t.title, run: () => switchTab("goals") });
    }
  });
  state.ideas.forEach((i) => {
    if ((i.title || "").toLowerCase().includes(q) || (i.description || "").toLowerCase().includes(q)) {
      hits.push({ tag: "רעיון", title: i.title, run: () => switchTab("ideas") });
    }
  });
  state.notes.forEach((n) => {
    if ((n.title || "").toLowerCase().includes(q) || (n.content || "").toLowerCase().includes(q)) {
      hits.push({ tag: "פתק", title: n.title, run: () => { switchTab("library"); switchLibraryTab("notes"); } });
    }
  });
  state.sites.forEach((s) => {
    if ((s.slug || "").toLowerCase().includes(q)) {
      hits.push({ tag: "אתר", title: `🌐 ${s.slug}`, run: () => { closeDrawer(); openSitePreview(s.slug, s.url); } });
    }
  });

  if (!hits.length) {
    el.drawerSearchResults.innerHTML = `<div class="empty-hint">לא נמצאו תוצאות עבור "${escapeHtml(q)}"</div>`;
    return;
  }
  hits.slice(0, 20).forEach((h) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "search-res-item";
    btn.innerHTML = `<span class="search-res-tag">${escapeHtml(h.tag)}</span><span class="search-res-title">${escapeHtml(h.title)}</span>`;
    btn.addEventListener("click", () => {
      el.drawerSearchInput.value = "";
      el.drawerSearchResults.classList.add("hidden");
      el.drawerMainSections.classList.remove("hidden");
      closeDrawer();
      h.run();
    });
    el.drawerSearchResults.appendChild(btn);
  });
});

// Drawer Footer & Connectors buttons
document.getElementById("drawerSettingsBtn").addEventListener("click", () => { closeDrawer(); openPersonalArea(); });
document.getElementById("drawerNewChatBtn").addEventListener("click", () => { closeDrawer(); exitSpace(false); switchTab("chat"); createNewSession(); });
document.getElementById("drawerConnectorsBtn").addEventListener("click", () => { closeDrawer(); refreshChannelsStatus(); channelsModal.classList.remove("hidden"); });
el.topSettingsBtn.addEventListener("click", openPersonalArea);

// --- Center 3D Avatar & Popovers ---

function renderTopHelmet() {
  const info = window.getAvatarInfo ? window.getAvatarInfo(state.avatarHero || "jarvis") : { name: "Jarvis", img: "/static/avatars/jarvis.jpg" };
  if (el.centerAvatarImg) el.centerAvatarImg.src = info.img;
  if (el.centerAvatarName) {
    const label = state.avatarHero === "jarvis" ? (state.settings?.agent_name || "Jarvis") : info.name;
    el.centerAvatarName.textContent = label;
  }
  if (info.aura1) document.documentElement.style.setProperty("--aura-1", info.aura1);
  if (info.aura2) document.documentElement.style.setProperty("--aura-2", info.aura2);
}

function setHelmetThinking(active, statusText = "חושב...") {
  if (el.topHelmetStage) el.topHelmetStage.classList.toggle("is-thinking", Boolean(active));
  if (el.centerThinkingBadge) {
    el.centerThinkingBadge.classList.toggle("hidden", !active);
    if (active && statusText) el.centerThinkingBadge.textContent = statusText;
  }
}

function closeAllPopovers() {
  el.helmetPopover.classList.add("hidden");
  el.composerPlusPopover.classList.add("hidden");
  el.popoverBackdrop.classList.add("hidden");
}

function openPopover(popEl) {
  const wasHidden = popEl.classList.contains("hidden");
  closeAllPopovers();
  if (wasHidden) {
    popEl.classList.remove("hidden");
    el.popoverBackdrop.classList.remove("hidden");
  }
}

el.popoverBackdrop.addEventListener("click", (e) => {
  e.preventDefault();
  e.stopPropagation();
  closeAllPopovers();
  armClickShield();
});

el.topHelmetBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  openPopover(el.helmetPopover);
});

el.composerPlusBtn.addEventListener("click", (e) => {
  e.stopPropagation();
  openPopover(el.composerPlusPopover);
});

document.getElementById("plusAttachFileBtn").addEventListener("click", () => {
  closeAllPopovers();
  el.fileInput.click();
});
document.getElementById("plusGenImageBtn").addEventListener("click", () => {
  closeAllPopovers();
  el.messageInput.value = "צור לי תמונה של: ";
  syncComposerButtons();
  el.messageInput.focus();
});
document.getElementById("plusBuildSiteBtn").addEventListener("click", () => {
  closeAllPopovers();
  el.messageInput.value = "בנה לי אתר מעוצב חי בנושא: ";
  syncComposerButtons();
  el.messageInput.focus();
});
document.getElementById("plusModelBtn").addEventListener("click", () => {
  openPopover(el.helmetPopover);
});
document.getElementById("plusExportBtn").addEventListener("click", () => {
  closeAllPopovers();
  if (!state.sessionId) return showToast("אין שיחה פעילה לייצוא");
  window.open(`/api/sessions/${state.sessionId}/export?fmt=md`, "_blank");
});

function updatePlusModelSummary() {
  const activeM = state.models.find((m) => m.id === el.modelSelect.value);
  const activeT = THINKING_OPTIONS.find((t) => t.id === (el.thinkingSelect.value || "low"));
  if (el.plusModelSummary) {
    el.plusModelSummary.textContent = `${activeM ? activeM.name : "Gemini"} · ${activeT ? activeT.label : "מאוזן"}`;
  }
}

function renderModelPopover() {
  const current = el.modelSelect.value;
  el.modelOptionsList.innerHTML = "";
  state.models.forEach((m) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `pop-option ${m.id === current ? "active" : ""}`;
    const provIcon = m.provider === "anthropic" ? "A" : m.provider === "openai" ? "O" : "G";
    btn.innerHTML = `
      <div class="pop-orb">${provIcon}</div>
      <div class="pop-info">
        <div class="pop-name">${escapeHtml(m.name)} <span class="pop-badge">${escapeHtml(m.badge)}</span></div>
        <div class="pop-desc">${escapeHtml(m.description || "")}</div>
      </div>
    `;
    btn.addEventListener("click", () => {
      el.modelSelect.value = m.id;
      renderModelPopover();
      updatePlusModelSummary();
      showToast(`מודל: ${m.name}`);
    });
    el.modelOptionsList.appendChild(btn);
  });
  updatePlusModelSummary();
}

function renderThinkingAndModePopover() {
  const curThink = el.thinkingSelect.value || "low";
  el.thinkingOptionsList.innerHTML = "";
  THINKING_OPTIONS.forEach((t) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `pop-option ${t.id === curThink ? "active" : ""}`;
    btn.innerHTML = `
      <div class="pop-orb">${t.icon}</div>
      <div class="pop-info">
        <div class="pop-name">${t.label}</div>
        <div class="pop-desc">${t.desc}</div>
      </div>
    `;
    btn.addEventListener("click", () => {
      el.thinkingSelect.value = t.id;
      renderThinkingAndModePopover();
      updatePlusModelSummary();
    });
    el.thinkingOptionsList.appendChild(btn);
  });

  el.modeOptionsList.innerHTML = "";
  MODE_OPTIONS.forEach((m) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `mode-chip ${m.id === state.mode ? "active" : ""}`;
    btn.textContent = m.label;
    btn.addEventListener("click", () => {
      state.mode = m.id;
      renderThinkingAndModePopover();
      showToast(`מצב עבודה: ${m.label}`);
    });
    el.modeOptionsList.appendChild(btn);
  });
  updatePlusModelSummary();
}

// --- Spaces Management (MORE section in Drawer) ---

const createSpaceModal = document.getElementById("createSpaceModal");
let chosenSpaceEmoji = "✨";

document.getElementById("drawerCreateSpaceBtn").addEventListener("click", () => {
  closeDrawer();
  document.getElementById("spaceNameInput").value = "";
  document.getElementById("spaceInstructionsInput").value = "";
  createSpaceModal.classList.remove("hidden");
  document.getElementById("spaceNameInput").focus();
});

document.getElementById("closeCreateSpaceBtn").addEventListener("click", () => {
  createSpaceModal.classList.add("hidden");
});

document.querySelectorAll("#spaceEmojiRow .emoji-chip").forEach((chip) => {
  chip.addEventListener("click", () => {
    document.querySelectorAll("#spaceEmojiRow .emoji-chip").forEach((c) => c.classList.remove("active"));
    chip.classList.add("active");
    chosenSpaceEmoji = chip.dataset.emoji || "✨";
  });
});

document.getElementById("createSpaceForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const name = document.getElementById("spaceNameInput").value.trim();
  const instructions = document.getElementById("spaceInstructionsInput").value.trim();
  if (!name) return;
  const res = await fetch("/api/spaces", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, icon: chosenSpaceEmoji, instructions }),
  }).then((r) => r.json());
  createSpaceModal.classList.add("hidden");
  await loadSpaces();
  if (res.space) openSpace(res.space);
  showToast(`נוצר מרחב: ${name}`);
});

async function loadSpaces() {
  try {
    const data = await fetch("/api/spaces").then((r) => r.json());
    state.spaces = data.spaces || [];
  } catch {
    state.spaces = [];
  }
  renderDrawerSpaces();
}

function renderDrawerSpaces() {
  el.drawerSpacesList.innerHTML = "";
  // Show user Spaces
  state.spaces.forEach((sp) => {
    const row = document.createElement("div");
    row.className = "drawer-space-row";
    const isActive = state.activeSpace && state.activeSpace.id === sp.id;
    row.innerHTML = `
      <button type="button" class="drawer-item ${isActive ? "active" : ""}">
        <span class="drawer-ico">${escapeHtml(sp.icon || "✨")}</span>
        <span class="drawer-item-text" dir="auto">${escapeHtml(sp.name)}</span>
      </button>
      <button type="button" class="drawer-space-del" title="מחק מרחב">✕</button>
    `;
    row.querySelector(".drawer-item").addEventListener("click", () => openSpace(sp));
    row.querySelector(".drawer-space-del").addEventListener("click", async (e) => {
      e.stopPropagation();
      await fetch(`/api/spaces/${sp.id}`, { method: "DELETE" });
      if (state.activeSpace && state.activeSpace.id === sp.id) exitSpace(false);
      loadSpaces();
    });
    el.drawerSpacesList.appendChild(row);
  });

  // Also show user's created Websites right underneath (matching Image 2's site items)
  state.sites.forEach((site) => {
    const row = document.createElement("div");
    row.className = "drawer-space-row";
    row.innerHTML = `
      <button type="button" class="drawer-item">
        <span class="drawer-ico">🌐</span>
        <span class="drawer-item-text" dir="auto">${escapeHtml(site.slug)}</span>
      </button>
    `;
    row.querySelector(".drawer-item").addEventListener("click", () => {
      closeDrawer();
      openSitePreview(site.slug, site.url);
    });
    el.drawerSpacesList.appendChild(row);
  });
}

async function openSpace(space) {
  state.activeSpace = space;
  el.spaceBannerIcon.textContent = space.icon || "✨";
  el.spaceBannerName.textContent = space.name;
  el.spaceBanner.classList.remove("hidden");
  switchTab("chat");
  renderDrawerSpaces();
  await selectSession(space.session_id);
}

function exitSpace(reloadMain = true) {
  state.activeSpace = null;
  el.spaceBanner.classList.add("hidden");
  renderDrawerSpaces();
  renderNavigation();
  if (reloadMain) {
    state.sessionId = null;
    el.messagesList.innerHTML = "";
    el.welcomeScreen.classList.remove("hidden");
  }
}

el.exitSpaceBtn.addEventListener("click", () => exitSpace(true));

// --- Feed Tab ---

async function loadFeed() {
  try {
    const data = await fetch("/api/feed").then((r) => r.json());
    state.feedItems = data.items || [];
    if (el.feedPromptInput) el.feedPromptInput.value = data.feed_prompt || "";
  } catch {
    state.feedItems = [];
  }
  renderFeed();
}

function renderFeed() {
  el.feedList.innerHTML = "";
  if (!state.feedItems.length) {
    el.feedList.innerHTML = `
      <div class="jarvis-card">
        <div class="jarvis-card-heading">הפיד האישי שלך מוכן</div>
        <p class="muted-text">הגדר למעלה אילו נושאים מעניינים אותך ולחץ על "✨ רענן עם Jarvis" כדי לקבל עדכונים וסיכומים מותאמים אישית.</p>
      </div>
    `;
    return;
  }
  state.feedItems.forEach((item) => {
    const card = document.createElement("div");
    card.className = "card-item";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <span class="card-tag">${escapeHtml(item.topic || "פיד")}</span>
        <div class="card-title">${escapeHtml(item.title)}</div>
        <div class="card-body">${escapeHtml(item.summary)}</div>
        <div class="card-actions-row">
          <button type="button" class="card-mini-btn discuss-btn">💬 דבר על זה בצ'אט</button>
          <button type="button" class="card-mini-btn save-note-btn">📝 שמור לפתקים</button>
        </div>
      </div>
      <button class="del-btn" title="מחק">✕</button>
    `;
    card.querySelector(".discuss-btn").addEventListener("click", () => {
      switchTab("chat");
      sendMessage(`בוא נרחיב על הנושא מהפיד שלי: "${item.title}": ${item.summary}`);
    });
    card.querySelector(".save-note-btn").addEventListener("click", async () => {
      await fetch("/api/notes", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: item.title, content: item.summary, tags: item.topic || "feed" }),
      });
      loadNotes();
      showToast("נשמר לספרייה (פתקים) ✓");
    });
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/feed/${item.id}`, { method: "DELETE" });
      loadFeed();
    });
    el.feedList.appendChild(card);
  });
}

document.getElementById("feedPromptForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const prompt = el.feedPromptInput.value.trim();
  await fetch("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ feed_prompt: prompt }),
  });
  showToast("העדפות הפיד נשמרו ✓");
});

document.getElementById("refreshFeedAiBtn").addEventListener("click", async () => {
  const topics = el.feedPromptInput.value.trim() || "כלי AI חדשים, חדשות טכנולוגיה, פרודוקטיביות ומדע";
  await fetch("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ feed_prompt: topics }),
  });
  switchTab("chat");
  sendMessage(`צור לי עדכון פיד אישי קצר ומעניין להיום בנושאים: ${topics}. הצג 3 פריטים מרכזיים עם כותרות וסיכום חד לכל אחד.`);
});

// --- Ideas Tab ---

async function loadIdeas() {
  try {
    const data = await fetch("/api/ideas").then((r) => r.json());
    state.ideas = data.ideas || [];
  } catch {
    state.ideas = [];
  }
  renderIdeas();
}

function renderIdeas() {
  el.ideasList.innerHTML = "";
  if (!state.ideas.length) {
    el.ideasList.innerHTML = `
      <div class="jarvis-card">
        <div class="jarvis-card-heading">רעיונות והשראה 💡</div>
        <p class="muted-text">שמור כאן רעיונות חדשים או לחץ על "💡 הצע רעיונות" כדי ש-Jarvis יציע לך רעיונות על סמך מה שדיברתם עליו.</p>
      </div>
    `;
    return;
  }
  state.ideas.forEach((idea) => {
    const card = document.createElement("div");
    card.className = "card-item";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <span class="card-tag">${escapeHtml(idea.category || "כללי")}</span>
        <div class="card-title">${escapeHtml(idea.title)}</div>
        ${idea.description ? `<div class="card-body">${escapeHtml(idea.description)}</div>` : ""}
        <div class="card-actions-row">
          <button type="button" class="card-mini-btn to-task-btn">☑️ הפוך למשימה</button>
          <button type="button" class="card-mini-btn chat-idea-btn">💬 פתח בצ'אט</button>
        </div>
      </div>
      <button class="del-btn" title="מחק">✕</button>
    `;
    card.querySelector(".to-task-btn").addEventListener("click", async () => {
      await fetch("/api/tasks", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: idea.title, notes: idea.description || "", priority: "medium" }),
      });
      await loadTasks();
      showToast("הרעיון הועבר למשימות ✓");
    });
    card.querySelector(".chat-idea-btn").addEventListener("click", () => {
      switchTab("chat");
      sendMessage(`בוא נפתח את הרעיון הזה ביחד: "${idea.title}"${idea.description ? `: ${idea.description}` : ""}`);
    });
    card.querySelector(".del-btn").addEventListener("click", async () => {
      await fetch(`/api/ideas/${idea.id}`, { method: "DELETE" });
      loadIdeas();
    });
    el.ideasList.appendChild(card);
  });
}

document.getElementById("addIdeaForm").addEventListener("submit", async (e) => {
  e.preventDefault();
  const title = document.getElementById("ideaTitleInput").value.trim();
  const description = document.getElementById("ideaDescInput").value.trim();
  const category = document.getElementById("ideaCatInput").value;
  if (!title) return;
  await fetch("/api/ideas", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title, description, category }),
  });
  e.target.reset();
  loadIdeas();
  showToast("הרעיון נשמר ✓");
});

document.getElementById("generateIdeasAiBtn").addEventListener("click", () => {
  switchTab("chat");
  sendMessage("תציע לי 4 רעיונות מעשיים ומעניינים לפרויקטים, תוכן או שיפור היומיום שלי, בהתבסס על מה שאתה זוכר עליי ועל המשימות שלי.");
});

// --- Library Sub-tabs ---

function switchLibraryTab(libId) {
  document.querySelectorAll(".lib-tab").forEach((b) => b.classList.toggle("active", b.dataset.lib === libId));
  document.querySelectorAll(".lib-panel").forEach((p) => p.classList.toggle("active", p.id === `lib-${libId}`));
}

document.querySelectorAll(".lib-tab").forEach((btn) => {
  btn.addEventListener("click", () => switchLibraryTab(btn.dataset.lib));
});

// --- Markdown & Code Block Copy/Download ---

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
    dlBtn.textContent = "⬇ הורד";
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

  wrapper.querySelectorAll("a").forEach((a) => {
    a.target = "_blank";
    a.rel = "noopener noreferrer";
  });
  return wrapper;
}

const TOOL_LABELS = {
  remember_fact: "🧠 שמירה בזיכרון",
  set_agent_name: "🏷️ שינוי שם הסוכן",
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

function createThinkingWidget(initialThinkingText = "", isLive = true) {
  const info = window.getAvatarInfo ? window.getAvatarInfo(state.avatarHero || "jarvis") : { img: "/static/avatars/jarvis.jpg" };
  const bar = document.createElement("div");
  bar.className = `jarvis-thinking-bar ${isLive ? "is-thinking" : ""}`;
  bar.innerHTML = `
    <div class="helmet-loader-wrap ${isLive ? "is-thinking" : ""}">
      <img src="${info.img}" alt="Jarvis" class="helmet-loader-img" />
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

// --- Theme & Settings ---

function applyTheme(themeMode, accentTheme) {
  const mode = themeMode === "light" ? "light" : "dark";
  const accent = accentTheme || "ironman";
  document.documentElement.setAttribute("data-theme", mode);
  document.documentElement.setAttribute("data-accent", accent);
  localStorage.setItem("jarvis_theme", mode);
  localStorage.setItem("jarvis_accent", accent);
}

function applyUserSettings(settings, user) {
  state.settings = settings;
  state.user = user;
  state.avatarHero = settings.avatar_hero === "stark" ? "hulk" : (settings.avatar_hero || "jarvis");
  renderTopHelmet();

  const aName = settings.agent_name || "Jarvis";
  el.agentNameTitle.textContent = aName;
  el.welcomeAgentName.textContent = aName;
  document.title = aName;

  const dName = user.display_name || user.username;
  el.welcomeUserName.textContent = dName;

  applyTheme(settings.theme_mode, settings.accent_theme);

  if (settings.default_model) el.modelSelect.value = settings.default_model;
  const savedThink = settings.default_thinking;
  el.thinkingSelect.value = (!savedThink || savedThink === "minimal") ? "medium" : savedThink;
  state.mode = settings.default_mode || "assistant";
  renderModelPopover();
  renderThinkingAndModePopover();
}

// --- Auth & Bootstrap ---

async function bootstrap() {
  try {
    const savedTheme = localStorage.getItem("jarvis_theme");
    const savedAccent = localStorage.getItem("jarvis_accent");
    if (savedTheme) applyTheme(savedTheme, savedAccent || "ironman");

    renderNavigation();

    try {
      const cfgResp = await fetch("/api/config");
      if (cfgResp.ok) {
        const cfg = await cfgResp.json();
        state.models = cfg.models || [];
        el.modelSelect.innerHTML = "";
        state.models.forEach((m) => {
          const opt = document.createElement("option");
          opt.value = m.id;
          opt.textContent = m.name;
          el.modelSelect.appendChild(opt);
        });
      }
    } catch (e) {
      console.warn("Config load error:", e);
    }
    renderModelPopover();
    renderThinkingAndModePopover();

    const meResp = await fetch("/api/auth/me");
    const me = meResp.ok ? await meResp.json() : { authenticated: false };
    if (!me.authenticated) {
      el.authScreen.classList.remove("hidden");
      el.appShell.classList.add("hidden");
      return;
    }
    await enterApp(me);
  } catch (err) {
    console.error("Bootstrap error:", err);
    el.authScreen.classList.remove("hidden");
    el.appShell.classList.add("hidden");
    if (el.authError) {
      el.authError.textContent = "שגיאה בטעינת המערכת. נסה לרענן שוב";
      el.authError.classList.remove("hidden");
    }
  }
}

async function enterApp(authData) {
  el.authScreen.classList.add("hidden");
  el.appShell.classList.remove("hidden");
  state.stats = authData.stats || {};
  applyUserSettings(authData.settings || {}, authData.user || { username: "user", display_name: "משתמש" });
  await Promise.allSettled([
    loadSessions(),
    loadMemory(),
    loadTasks(),
    loadNotes(),
    loadWebsites(),
    loadSpaces(),
    loadIdeas(),
    loadFeed(),
    refreshChannelsStatus(),
  ]);
  renderNavigation();
}

document.querySelectorAll(".auth-tab").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".auth-tab").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.authMode = tab.dataset.mode;
    el.displayNameField.classList.toggle("hidden", state.authMode !== "register");
    document.getElementById("recoveryField").classList.toggle("hidden", state.authMode === "login");
    document.getElementById("recoveryLabel").textContent =
      state.authMode === "reset" ? "מילת השחזור שלך (חובה)" : "מילת שחזור (אופציונלי, למקרה שתשכח סיסמה)";
    document.getElementById("passwordLabel").textContent =
      state.authMode === "reset" ? "סיסמה חדשה" : "סיסמה";
    el.authSubmitBtn.textContent =
      state.authMode === "register"
        ? "צור חשבון והיכנס"
        : state.authMode === "reset"
        ? "אפס סיסמה והיכנס"
        : "כניסה למערכת";
    el.authError.classList.add("hidden");
  });
});

el.authForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  el.authError.classList.add("hidden");
  const recoveryWord = document.getElementById("authRecoveryWord").value.trim();
  let endpoint = "/api/auth/login";
  let payload = {
    username: el.authUsername.value.trim(),
    password: el.authPassword.value,
    remember: el.authRemember.checked,
  };
  if (state.authMode === "register") {
    endpoint = "/api/auth/register";
    payload.display_name = el.authDisplayName.value.trim();
    payload.recovery_word = recoveryWord;
  } else if (state.authMode === "reset") {
    endpoint = "/api/auth/reset-password";
    payload = {
      username: el.authUsername.value.trim(),
      recovery_word: recoveryWord,
      new_password: el.authPassword.value,
      remember: el.authRemember.checked,
    };
  }
  const resp = await fetch(endpoint, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await resp.json();
  if (!resp.ok) {
    el.authError.textContent = data.detail || "שגיאת התחברות";
    el.authError.classList.remove("hidden");
    return;
  }
  if (data.token && el.authRemember.checked) {
    localStorage.setItem("jarvis_auth_token", data.token);
  } else {
    localStorage.removeItem("jarvis_auth_token");
  }
  el.authForm.reset();
  enterApp(data);
});

// --- Data Loaders ---

async function loadSessions() {
  const data = await fetch("/api/sessions").then((r) => r.json());
  state.sessions = data.sessions || [];
  el.sessionsList.innerHTML = "";
  if (!state.sessions.length) {
    el.sessionsList.innerHTML = `<div class="empty-hint">אין עדיין שיחות. התחל שיחה חדשה!</div>`;
    return;
  }
  state.sessions.forEach((s) => {
    const item = document.createElement("div");
    item.className = "card-item clickable";
    item.innerHTML = `
      <div style="min-width:0;flex:1">
        <div class="card-title">${escapeHtml(s.title)}</div>
        <div class="card-body">${s.message_count || 0} הודעות · ${escapeHtml(s.model || "")}</div>
      </div>
      <button class="del-btn" title="מחק">✕</button>
    `;
    item.addEventListener("click", (e) => {
      if (e.target.classList.contains("del-btn")) return;
      exitSpace(false);
      switchTab("chat");
      selectSession(s.id);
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
  scrollToBottom();
  syncScrollBottomBtn();
}

function appendMediaCard(container, item) {
  const card = document.createElement("div");
  card.className = "media-card";
  card.innerHTML = `
    <img src="${item.url}" alt="${escapeHtml(item.prompt || "Generated Image")}" />
    <div class="media-card-bar">
      <span>🖼️ תמונה שנוצרה</span>
      <a href="${item.url}" download="${escapeHtml(item.filename || "jarvis-image.png")}" class="code-btn" style="text-decoration:none">⬇ הורד</a>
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

// --- Message Swipe-to-Reply & Long-Press Action Sheet ---

const msgActionModal = document.getElementById("msgActionModal");

function setReplyTarget(text) {
  const snippet = (text || "").replace(/\s+/g, " ").trim().slice(0, 110);
  if (!snippet) return;
  state.replyToText = snippet;
  el.replyPreviewText.textContent = `↩️ משיב: "${snippet}${text.length > 110 ? "…" : ""}"`;
  el.replyPreview.classList.remove("hidden");
  el.messageInput.focus();
}

function clearReplyTarget() {
  state.replyToText = "";
  el.replyPreview.classList.add("hidden");
}

el.cancelReplyBtn.addEventListener("click", clearReplyTarget);

function openMsgActionSheet(msgDiv, msgId, text) {
  state.activeActionMsg = { div: msgDiv, id: msgId, text: text || "" };
  msgActionModal.classList.remove("hidden");
}

document.getElementById("actReplyBtn").addEventListener("click", () => {
  if (state.activeActionMsg) setReplyTarget(state.activeActionMsg.text);
  msgActionModal.classList.add("hidden");
});
document.getElementById("actCopyBtn").addEventListener("click", () => {
  if (state.activeActionMsg) {
    navigator.clipboard.writeText(state.activeActionMsg.text);
    showToast("הטקסט הועתק!");
  }
  msgActionModal.classList.add("hidden");
});
document.getElementById("actResendBtn").addEventListener("click", () => {
  if (state.activeActionMsg) {
    el.messageInput.value = state.activeActionMsg.text;
    el.messageInput.dispatchEvent(new Event("input"));
    el.messageInput.focus();
  }
  msgActionModal.classList.add("hidden");
});
document.getElementById("actSelectBtn").addEventListener("click", () => {
  if (state.activeActionMsg) {
    const bubble = state.activeActionMsg.div.querySelector(".msg-bubble");
    if (bubble) {
      const range = document.createRange();
      range.selectNodeContents(bubble);
      const sel = window.getSelection();
      sel.removeAllRanges();
      sel.addRange(range);
    }
  }
  msgActionModal.classList.add("hidden");
});
document.getElementById("actDeleteBtn").addEventListener("click", async () => {
  const target = state.activeActionMsg;
  msgActionModal.classList.add("hidden");
  if (!target) return;
  if (target.id) await fetch(`/api/messages/${target.id}`, { method: "DELETE" });
  target.div.remove();
  showToast("ההודעה נמחקה");
});

function wireMessageGestures(div, msgId, text) {
  div.addEventListener("contextmenu", (e) => {
    if (window.getSelection().toString().trim()) return;
    e.preventDefault();
    openMsgActionSheet(div, msgId, text);
  });

  let startX = 0, startY = 0, holdTimer = null, moved = false;
  div.addEventListener("touchstart", (e) => {
    if (!e.touches.length) return;
    startX = e.touches[0].clientX;
    startY = e.touches[0].clientY;
    moved = false;
    holdTimer = setTimeout(() => {
      if (!moved) {
        if (navigator.vibrate) navigator.vibrate(20);
        openMsgActionSheet(div, msgId, text);
      }
    }, 520);
  }, { passive: true });

  div.addEventListener("touchmove", (e) => {
    if (!e.touches.length) return;
    const dx = e.touches[0].clientX - startX;
    const dy = Math.abs(e.touches[0].clientY - startY);
    if (Math.abs(dx) > 10 || dy > 10) {
      moved = true;
      clearTimeout(holdTimer);
    }
    if (Math.abs(dx) > 18 && dy < 40 && startX > 36 && startX < window.innerWidth - 36) {
      div.style.transform = `translateX(${Math.max(-68, Math.min(68, dx * 0.55))}px)`;
    }
  }, { passive: true });

  div.addEventListener("touchend", (e) => {
    clearTimeout(holdTimer);
    div.style.transform = "";
    if (!e.changedTouches.length) return;
    const dx = e.changedTouches[0].clientX - startX;
    const dy = Math.abs(e.changedTouches[0].clientY - startY);
    if (Math.abs(dx) > 60 && dy < 45 && startX > 36 && startX < window.innerWidth - 36) {
      setReplyTarget(text);
    }
  }, { passive: true });
}

function appendStaticMessage(msg) {
  const div = document.createElement("div");
  div.className = `msg ${msg.role}`;
  if (msg.id) div.dataset.msgId = msg.id;
  if (msg.role === "model" && msg.meta && msg.meta.thinking) div.appendChild(createThinkingWidget(msg.meta.thinking, false));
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
    if (msg.meta && Array.isArray(msg.meta.media)) msg.meta.media.forEach((m) => appendMediaCard(bubble, m));
    if (msg.meta && Array.isArray(msg.meta.exports)) msg.meta.exports.forEach((ex) => appendExportCard(bubble, ex));
  }
  div.appendChild(bubble);
  if (msg.role === "model" && msg.content) attachMessageActions(div, msg.content);
  wireMessageGestures(div, msg.id || null, msg.content || "");
  el.messagesList.appendChild(div);
}

// --- Memory, Tasks (Goals), Notes, Websites ---

async function loadMemory() {
  const data = await fetch("/api/memory").then((r) => r.json());
  state.facts = data.facts || [];
  el.memoryCount.textContent = state.facts.length;
  el.memoryList.innerHTML = "";
  if (!state.facts.length) {
    el.memoryList.innerHTML = `<div class="empty-hint">עדיין אין עובדות שמורות. ספר לי עליך!</div>`;
    return;
  }
  state.facts.forEach((f) => {
    const card = document.createElement("div");
    card.className = "card-item";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <span class="card-tag">${escapeHtml(f.category)}</span>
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
  state.tasks = tData.tasks || [];
  state.reminders = (rData.reminders || []).filter((r) => r.status === "pending");
  const openCount = state.tasks.filter((t) => t.status === "pending").length + state.reminders.length;
  el.tasksCount.textContent = openCount;
  renderTasksList();
  renderNavigation();
}

function renderTasksList() {
  el.tasksList.innerHTML = "";
  const filteredTasks = state.tasks.filter((t) => {
    if (state.taskFilter === "pending") return t.status === "pending";
    if (state.taskFilter === "done") return t.status === "done";
    return true;
  });

  if (state.taskFilter !== "done") {
    state.reminders.forEach((r) => {
      const card = document.createElement("div");
      card.className = "card-item";
      card.innerHTML = `
        <div style="min-width:0;flex:1">
          <span class="card-tag">⏰ תזכורת</span>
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
  }

  if (!filteredTasks.length && (state.taskFilter === "done" || !state.reminders.length)) {
    el.tasksList.innerHTML = `<div class="empty-hint">אין משימות להצגה בקטגוריה זו.</div>`;
    return;
  }

  filteredTasks.forEach((t) => {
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

document.querySelectorAll("#taskFilterPills .filter-pill").forEach((pill) => {
  pill.addEventListener("click", () => {
    document.querySelectorAll("#taskFilterPills .filter-pill").forEach((p) => p.classList.remove("active"));
    pill.classList.add("active");
    state.taskFilter = pill.dataset.filter || "all";
    renderTasksList();
  });
});

async function loadNotes() {
  const data = await fetch("/api/notes").then((r) => r.json());
  state.notes = data.notes || [];
  el.notesCount.textContent = state.notes.length;
  el.notesList.innerHTML = "";
  if (!state.notes.length) {
    el.notesList.innerHTML = `<div class="empty-hint">אין פתקים שמורים עדיין.</div>`;
    return;
  }
  state.notes.forEach((n) => {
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
  state.sites = data.sites || [];
  el.sitesCount.textContent = state.sites.length;
  el.sitesList.innerHTML = "";
  renderDrawerSpaces();
  if (!state.sites.length) {
    el.sitesList.innerHTML = `<div class="empty-hint">עדיין לא נבנו אתרים. בקש מ-Jarvis לבנות לך אתר מעוצב!</div>`;
    return;
  }
  state.sites.forEach((s) => {
    const card = document.createElement("div");
    card.className = "card-item clickable";
    card.innerHTML = `
      <div style="min-width:0;flex:1">
        <div class="card-title">🌐 ${escapeHtml(s.slug)}</div>
        <div class="card-body">${escapeHtml(s.url)}</div>
      </div>
      <button class="del-btn">✕</button>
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

// --- Composer Mic / Send Switch & Streaming Chat ---

function syncComposerButtons() {
  const hasContent = Boolean(el.messageInput.value.trim() || state.attachedFile || state.isStreaming);
  el.voiceBtn.classList.toggle("hidden", hasContent);
  el.sendBtn.classList.toggle("hidden", !hasContent);
}

function setSendBtnStopping(stopping) {
  if (stopping) {
    el.sendBtn.classList.add("is-stopping");
    el.sendBtn.title = "עצור שליחה";
    el.sendBtn.innerHTML = `<span style="font-size:13px;color:#fff">■</span>`;
  } else {
    el.sendBtn.classList.remove("is-stopping");
    el.sendBtn.title = "שלח";
    el.sendBtn.innerHTML = `<svg><use href="#ico-send"/></svg>`;
  }
  syncComposerButtons();
}

function stopGeneration() {
  if (state.abortController) {
    state.abortController.abort();
    state.abortController = null;
  }
}

async function sendMessage(text) {
  if (state.isStreaming) {
    stopGeneration();
    return;
  }
  const rawTrimmed = (text || "").trim();
  if (!rawTrimmed && !state.attachedFile) return;
  if (!state.sessionId) await createNewSession();

  let finalPrompt = rawTrimmed;
  if (state.replyToText) {
    finalPrompt = `[בתגובה להודעה: "${state.replyToText}"]\n${finalPrompt}`;
  }
  if (state.activeSpace && state.activeSpace.instructions) {
    finalPrompt = `[מרחב: ${state.activeSpace.name} | הנחיות: ${state.activeSpace.instructions}]\n${finalPrompt}`;
  }
  clearReplyTarget();

  state.isStreaming = true;
  state.abortController = new AbortController();
  setSendBtnStopping(true);
  setHelmetThinking(true);
  el.welcomeScreen.classList.add("hidden");

  appendStaticMessage({
    role: "user",
    content: rawTrimmed || "(קובץ מצורף)",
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
  formData.append("message", finalPrompt);
  formData.append("model", el.modelSelect.value);
  formData.append("thinking_level", el.thinkingSelect.value);
  formData.append("mode", state.mode);
  formData.append("enable_web_search", el.webSearchToggle.checked ? "true" : "false");
  if (state.attachedFile) formData.append("file", state.attachedFile);

  el.messageInput.value = "";
  el.messageInput.style.height = "auto";
  clearAttachment();
  syncComposerButtons();

  let fullText = "";
  let fullThinking = "";
  const mediaList = [];
  const exportList = [];
  const refreshFlags = { sidebars: false, sites: false };
  const startedAt = Date.now();

  function finishThinking() {
    setHelmetThinking(false);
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
      signal: state.abortController.signal,
    });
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

        if (ev.type === "thinking_start") thinkingStatusEl.textContent = "חושב ומעבד...";
        else if (ev.type === "thinking") {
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
          if (["remember_fact", "forget_fact", "add_task", "complete_task", "delete_task", "save_note", "schedule_reminder"].includes(ev.tool)) refreshFlags.sidebars = true;
          if (ev.tool === "create_website") refreshFlags.sites = true;
          scrollToBottom();
        } else if (ev.type === "tool_result") {
          activityEl.querySelectorAll(`.tool-pill.running[data-tool="${ev.tool}"]`).forEach((p) => p.classList.remove("running"));
        } else if (ev.type === "media") mediaList.push(ev);
        else if (ev.type === "file_export") exportList.push(ev);
        else if (ev.type === "session_updated") loadSessions();
        else if (ev.type === "settings_updated" && ev.agent_name) {
          if (state.settings) state.settings.agent_name = ev.agent_name;
          el.agentNameTitle.textContent = ev.agent_name;
          el.welcomeAgentName.textContent = ev.agent_name;
          document.title = ev.agent_name;
          if (el.centerAvatarName) el.centerAvatarName.textContent = ev.agent_name;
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
          if (fullText) {
            attachMessageActions(modelMsg, fullText);
            wireMessageGestures(modelMsg, null, fullText);
          }
        }
      }
    }
  } catch (err) {
    finishThinking();
    bubbleEl.classList.remove("hidden");
    if (err.name === "AbortError") {
      bubbleEl.innerHTML = "";
      bubbleEl.appendChild(renderMarkdown(fullText ? fullText + "\n\n*(השליחה נעצרה)*" : "*(השליחה בוטלה)*"));
    } else {
      bubbleEl.innerHTML = `<span style="color:var(--danger)">שגיאה בחיבור: ${escapeHtml(err.message)}</span>`;
    }
  } finally {
    state.isStreaming = false;
    state.abortController = null;
    setSendBtnStopping(false);
    setHelmetThinking(false);
    loadSessions();
    if (refreshFlags.sidebars) { loadMemory(); loadTasks(); loadNotes(); }
    if (refreshFlags.sites) { loadWebsites(); showToast("🎨 אתר חדש פורסם בספרייה שלך!"); }
    scrollToBottom();
    syncScrollBottomBtn();
  }
}

function clearAttachment() {
  state.attachedFile = null;
  el.fileInput.value = "";
  el.attachmentPreview.classList.add("hidden");
  syncComposerButtons();
}

// --- Voice Input ---

let recognition = null;
el.voiceBtn.addEventListener("click", () => {
  const SpeechRec = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!SpeechRec) return showToast("הדפדפן לא תומך בזיהוי קולי");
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
    el.messageInput.value = Array.from(e.results).map((r) => r[0].transcript).join("");
    syncComposerButtons();
  };
  recognition.onend = () => {
    el.voiceBtn.classList.remove("recording");
    recognition = null;
  };
  recognition.start();
});

// --- Personal Area / Settings Modal ---

const personalModal = document.getElementById("personalModal");
const settingsBackBtn = document.getElementById("settingsBackBtn");
let chosenTheme = "dark";
let chosenAccent = "ironman";
let chosenAvatar = "jarvis";
let settingsTabHistory = ["identity"];

function activateSettingsSubtab(subId, pushHistory = true) {
  if (!subId) return;
  const current = settingsTabHistory[settingsTabHistory.length - 1];
  if (pushHistory && current !== subId) {
    settingsTabHistory.push(subId);
  }
  document.querySelectorAll(".subtab").forEach((x) => x.classList.toggle("active", x.dataset.sub === subId));
  document.querySelectorAll(".subpanel").forEach((x) => x.classList.toggle("active", x.id === `sub-${subId}`));
  if (settingsBackBtn) {
    settingsBackBtn.classList.toggle("hidden", settingsTabHistory.length <= 1);
  }
}

if (settingsBackBtn) {
  settingsBackBtn.addEventListener("click", () => {
    if (settingsTabHistory.length > 1) {
      settingsTabHistory.pop();
      const prev = settingsTabHistory[settingsTabHistory.length - 1];
      activateSettingsSubtab(prev, false);
    } else {
      personalModal.classList.add("hidden");
    }
  });
}

function renderAvatarPicker() {
  const grid = document.getElementById("avatarPickerGrid");
  if (!grid || !window.MARVEL_AVATARS) return;
  grid.innerHTML = "";
  Object.entries(window.MARVEL_AVATARS).forEach(([id, hero]) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `avatar-card ${id === chosenAvatar ? "active" : ""}`;
    btn.innerHTML = `
      <img src="${hero.img}" alt="${hero.name}" />
      <strong>${hero.name}</strong>
      <span>${hero.badge}</span>
    `;
    btn.addEventListener("click", () => {
      chosenAvatar = id;
      state.avatarHero = id;
      if (hero.accent) {
        chosenAccent = hero.accent;
        syncThemeChips();
        applyTheme(chosenTheme, chosenAccent);
      }
      renderTopHelmet();
      renderAvatarPicker();
    });
    grid.appendChild(btn);
  });
}

async function openPersonalArea() {
  closeDrawer();
  closeAllPopovers();
  settingsTabHistory = ["identity"];
  activateSettingsSubtab("identity", false);
  const data = await fetch("/api/settings").then((r) => r.json());
  const s = data.settings;
  const st = data.stats;
  document.getElementById("setAgentName").value = s.agent_name || "Jarvis";
  document.getElementById("setPersonality").value = s.personality || "direct";
  document.getElementById("setCustomInstructions").value = s.custom_instructions || "";
  document.getElementById("statusGeminiKey").textContent = s.has_gemini_key ? "✓ מפתח אישי" : "ברירת מחדל";
  document.getElementById("statusAnthropicKey").textContent = s.has_anthropic_key ? "✓ מחובר" : "לא מוגדר";
  document.getElementById("statusOpenaiKey").textContent = s.has_openai_key ? "✓ מחובר" : "לא מוגדר";
  document.getElementById("setGeminiKey").value = "";
  document.getElementById("setAnthropicKey").value = "";
  document.getElementById("setOpenaiKey").value = "";
  document.getElementById("setBriefingEnabled").checked = Boolean(s.daily_briefing_enabled);
  document.getElementById("setBriefingHour").value = s.daily_briefing_hour || "08:00";

  chosenTheme = s.theme_mode || "dark";
  chosenAccent = s.accent_theme || "ironman";
  chosenAvatar = s.avatar_hero === "stark" ? "hulk" : (s.avatar_hero || "jarvis");
  syncThemeChips();
  renderAvatarPicker();

  document.getElementById("userStatsGrid").innerHTML = `
    <div class="stat-box"><strong>${st.sessions}</strong><span>שיחות</span></div>
    <div class="stat-box"><strong>${st.messages}</strong><span>הודעות</span></div>
    <div class="stat-box"><strong>${st.facts}</strong><span>זיכרון</span></div>
    <div class="stat-box"><strong>${st.tasks_done}</strong><span>משימות שהושלמו</span></div>
    <div class="stat-box"><strong>${st.tasks_pending}</strong><span>משימות פתוחות</span></div>
    <div class="stat-box"><strong>${st.notes}</strong><span>פתקים</span></div>
  `;
  personalModal.classList.remove("hidden");
}

function syncThemeChips() {
  document.querySelectorAll("[data-theme-choice]").forEach((b) => b.classList.toggle("active", b.dataset.themeChoice === chosenTheme));
  document.querySelectorAll("[data-accent-choice]").forEach((b) => b.classList.toggle("active", b.dataset.accentChoice === chosenAccent));
}

document.querySelectorAll("[data-theme-choice]").forEach((b) => b.addEventListener("click", () => {
  chosenTheme = b.dataset.themeChoice;
  syncThemeChips();
  applyTheme(chosenTheme, chosenAccent);
}));
document.querySelectorAll("[data-accent-choice]").forEach((b) => b.addEventListener("click", () => {
  chosenAccent = b.dataset.accentChoice;
  syncThemeChips();
  applyTheme(chosenTheme, chosenAccent);
}));

document.querySelectorAll(".subtab").forEach((t) => {
  t.addEventListener("click", () => {
    activateSettingsSubtab(t.dataset.sub, true);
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
    avatar_hero: chosenAvatar,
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
  showToast("✅ ההגדרות נשמרו!");
});

document.getElementById("clearMemoryBtn").addEventListener("click", async () => {
  if (!confirm("למחוק את כל העובדות השמורות בזיכרון האישי שלך?")) return;
  await fetch("/api/memory", { method: "DELETE" });
  loadMemory();
  showToast("הזיכרון האישי נוקה.");
});

document.getElementById("changePasswordBtn").addEventListener("click", async () => {
  const current_password = document.getElementById("changeCurrPw").value;
  const new_password = document.getElementById("changeNewPw").value;
  const recovery_word = document.getElementById("changeRecoveryWord").value.trim();
  if (!current_password || !new_password) return showToast("הזן סיסמה נוכחית וסיסמה חדשה");
  const resp = await fetch("/api/auth/change-password", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ current_password, new_password, recovery_word: recovery_word || null }),
  });
  const data = await resp.json();
  if (!resp.ok) return showToast(`❌ ${data.detail || "שגיאה בעדכון סיסמה"}`);
  document.getElementById("changeCurrPw").value = "";
  document.getElementById("changeNewPw").value = "";
  document.getElementById("changeRecoveryWord").value = "";
  showToast("✅ הסיסמה עודכנה בהצלחה!");
});

document.getElementById("logoutBtn").addEventListener("click", async () => {
  await fetch("/api/auth/logout", { method: "POST" });
  localStorage.removeItem("jarvis_auth_token");
  personalModal.classList.add("hidden");
  state.user = null;
  state.sessionId = null;
  el.appShell.classList.add("hidden");
  el.authScreen.classList.remove("hidden");
});

document.getElementById("closePersonalBtn").addEventListener("click", () => personalModal.classList.add("hidden"));

// --- Command Palette (Ctrl+K) ---

const cmdModal = document.getElementById("cmdPaletteModal");
const cmdSearch = document.getElementById("cmdSearchInput");
const cmdList = document.getElementById("cmdList");

const COMMANDS = [
  { label: "➕ שיחה חדשה", run: () => { exitSpace(false); switchTab("chat"); createNewSession(); } },
  { label: "☑️ עבור למשימות (Goals)", run: () => switchTab("goals") },
  { label: "💡 עבור לרעיונות (Ideas)", run: () => switchTab("ideas") },
  { label: "📰 עבור לפיד (Feed)", run: () => switchTab("feed") },
  { label: "📚 עבור לספרייה (Library)", run: () => switchTab("library") },
  { label: "⚙️ פתח הגדרות ואזור אישי", run: () => openPersonalArea() },
  { label: "🔌 פתח Connectors (טלגרם / וואטסאפ)", run: () => { refreshChannelsStatus(); channelsModal.classList.remove("hidden"); } },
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

cmdSearch.addEventListener("input", () => renderCommands(cmdSearch.value.trim()));

window.addEventListener("keydown", (e) => {
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
    e.preventDefault();
    cmdSearch.value = "";
    renderCommands();
    cmdModal.classList.remove("hidden");
    cmdSearch.focus();
  } else if (e.key === "Escape") {
    closeAllPopovers();
    closeDrawer();
    [personalModal, cmdModal, createSpaceModal, document.getElementById("channelsModal"), document.getElementById("sitePreviewModal"), msgActionModal]
      .forEach((m) => m.classList.add("hidden"));
  }
});

// --- Connectors / Channels ---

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
    waB.textContent = wa.meta_configured || wa.twilio_configured ? "מוגדר" : "מוכן";
    waB.className = `ch-badge ${wa.meta_configured || wa.twilio_configured ? "ok" : ""}`;
  } catch {}
}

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

// --- Standard Listeners ---

el.chatForm.addEventListener("submit", (e) => {
  e.preventDefault();
  sendMessage(el.messageInput.value);
});

el.messageInput.addEventListener("keydown", (e) => {
  const isMobile = window.matchMedia("(pointer: coarse)").matches || window.innerWidth <= 860;
  if (e.key === "Enter" && !e.shiftKey && !isMobile) {
    e.preventDefault();
    sendMessage(el.messageInput.value);
  }
});

el.messageInput.addEventListener("input", () => {
  el.messageInput.style.height = "auto";
  el.messageInput.style.height = Math.min(el.messageInput.scrollHeight, 140) + "px";
  syncComposerButtons();
});

el.fileInput.addEventListener("change", () => {
  const f = el.fileInput.files[0];
  if (!f) return;
  state.attachedFile = f;
  el.attachmentName.textContent = `📎 ${f.name}`;
  el.attachmentPreview.classList.remove("hidden");
  syncComposerButtons();
});

el.removeAttachmentBtn.addEventListener("click", clearAttachment);

// Welcome card dashed suggestion buttons
document.querySelectorAll(".dashed-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    if (btn.dataset.action && btn.dataset.action.startsWith("tab:")) {
      switchTab(btn.dataset.action.slice(4));
      return;
    }
    if (btn.dataset.prompt) {
      el.messageInput.value = btn.dataset.prompt;
      el.messageInput.dispatchEvent(new Event("input"));
      el.messageInput.focus();
    }
  });
});

// Backdrop click-shield on all modals
document.querySelectorAll(".modal-backdrop").forEach((bd) => {
  bd.addEventListener("click", (e) => {
    if (e.target === bd) {
      e.preventDefault();
      e.stopPropagation();
      bd.classList.add("hidden");
      armClickShield();
    }
  });
});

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
  showToast("המשימה נוספה ✓");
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
  showToast("הפתק נשמר ✓");
});

setInterval(async () => {
  if (!state.user) return;
  try {
    const data = await fetch("/api/alerts").then((r) => r.json());
    (data.alerts || []).forEach((a) => showToast(`⏰ תזכורת: ${a.message}`));
  } catch {}
}, 15000);

renderTopHelmet();
bootstrap();
