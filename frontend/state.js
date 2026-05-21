// state.js — app state and validated transition functions.

const VALID_TRANSITIONS = {
    idle:     ["uploaded"],
    uploaded: ["idle", "detected"],
    detected: ["uploaded", "detected"],
};

const state = {
    // OCR
    stage:       "idle",
    pages:       [],
    currentFile: null,   // { path, name, size }
    pageIndex:   0,
    fileQueue:   [],     // [{ path, name, size }, ...]
    queueIndex:  0,

    // Auth
    user:        null,   // { username, email, name, level, department }
    loggedIn:    false,

    // Chat
    chatMessages: [],    // [{ role: 'user'|'bot'|'system', text: '...' }]
    activeTab:    'history',  // 'history' | 'chat' | 'conversations'
    conversationId: null,     // current conversation ID
    conversations: [],        // [{ id, title, files_used, mode, updated_at }, ...]
    chatMode:     'RAG',      // 'RAG' | 'Full Doc' | 'Small Talk'
    sessionContext: "",       // Full text context for the current session
    sessionContextName: "",   // Name of the document used as context
};

function setStage(next) {
    const allowed = VALID_TRANSITIONS[state.stage];
    if (!allowed || !allowed.includes(next)) {
        console.warn(`Invalid transition: ${state.stage} -> ${next}`);
        return;
    }
    state.stage = next;
    document.querySelector(".main").dataset.stage = next;
    document.getElementById("submit-label").textContent =
        next === "detected" ? "Đọc lại" : "Đọc văn bản";
}

function setFiles(files) {
    state.fileQueue = files;
    state.queueIndex = 0;
    state.currentFile = files[0];
    _updateFilePill();
    setStage("uploaded");
    // Reset left pane label
    var label = document.getElementById("pane-left-label-text");
    if (label) label.textContent = "TÀI LIỆU GỐC";
}

function setCurrentFile(file) {
    state.currentFile = file;
    _updateFilePill();
}

function _updateFilePill() {
    const f = state.currentFile;
    document.getElementById("file-name").textContent = f.name;
    const label = state.fileQueue.length > 1
        ? `${_formatSize(f.size).toUpperCase()}  ·  ${state.queueIndex + 1}/${state.fileQueue.length}`
        : _formatSize(f.size).toUpperCase();
    document.getElementById("file-size").textContent = label;
}

function setPages(pages) {
    state.pages = pages;
    state.pageIndex = 0;
}

function _formatSize(bytes) {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

// ── Auth ──────────────────────────────────────────────────────────────────

function login(email, user) {
    state.user = user;
    state.loggedIn = true;
    state.user.email = email;
}

function logout() {
    state.user = null;
    state.loggedIn = false;
    state.chatMessages = [];
    state.conversationId = null;
    state.conversations = [];
}

// ── Chat ──────────────────────────────────────────────────────────────────

function addChatMessage(role, text) {
    state.chatMessages.push({ role, text });
}

function clearChat() {
    state.chatMessages = [];
    state.conversationId = null;
}

function fullDocumentText() {
    return state.pages
        .map((page) => page.paragraphs.map((p) => p.text).join("\n"))
        .join("\n\n--- Trang moi ---\n\n");
}

function setConversationId(id) {
    state.conversationId = id;
}
