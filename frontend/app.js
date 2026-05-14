// app.js — event wiring, OCR, chat, auth, conversations.

const _form        = document.getElementById("upload-form");
const _dropZone    = document.getElementById("drop-zone");
const _submitBtn   = document.getElementById("submit-btn");
const _status      = document.getElementById("status");
const _statusText  = document.getElementById("status-text");
const _detMeta     = document.getElementById("detection-meta");
const _resultText    = document.getElementById("result-text");
const _resultSection = document.getElementById("result-section");
const _previewBtn    = document.getElementById("preview-btn");
const _copyBtn     = document.getElementById("copy-btn");
const _downloadBtn = document.getElementById("download-btn");
const _spinner     = document.getElementById("spinner");
const _toast       = document.getElementById("toast");
const _progressBox = document.getElementById("progress-box");
const _historyList = document.getElementById("history-list");
const _historyEmpty = document.getElementById("history-empty");

// Chat elements
const _chatMessages  = document.getElementById("chat-messages");
const _chatInput     = document.getElementById("chat-input");
const _chatSendBtn   = document.getElementById("chat-send-btn");
const _chatEmpty     = document.getElementById("chat-empty");

// Tab elements
const _tabHistory       = document.getElementById("tab-history");
const _tabChat          = document.getElementById("tab-chat");
const _tabConversations = document.getElementById("tab-conversations");
const _historyPanel     = document.getElementById("history-panel-content");
const _chatPanel        = document.getElementById("chat-panel-content");
const _convPanel        = document.getElementById("conversations-panel-content");

// Conversation elements
const _convList  = document.getElementById("conv-list");
const _convEmpty = document.getElementById("conv-empty");
const _convNewBtn = document.getElementById("conv-new-btn");

// Login elements
const _loginOverlay = document.getElementById("login-overlay");
const _loginForm    = document.getElementById("login-form");
const _loginError   = document.getElementById("login-error");
const _loginEmail   = document.getElementById("login-email");
const _loginPassword = document.getElementById("login-password");
const _userInfo     = document.getElementById("user-info");
const _userName     = document.getElementById("user-name");
const _logoutBtn    = document.getElementById("logout-btn");

const HISTORY_KEY = "chatboxocr_history";
const HISTORY_MAX = 20;
const FOLDER_KEY = "chatboxocr_folder";


// ── Helpers ───────────────────────────────────────────────────────────────────

function _hideStatus() { _status.classList.add("hidden"); }
function _showError(msg) {
    _statusText.textContent = "Loi: " + msg;
    _status.classList.remove("hidden");
}

let _toastTimer = null;
function _showToast(msg) {
    _toast.textContent = msg;
    _toast.classList.add("show");
    clearTimeout(_toastTimer);
    _toastTimer = setTimeout(() => _toast.classList.remove("show"), 1800);
}

function _fullText() {
    return state.pages
        .map((page) => page.paragraphs.map((p) => p.text).join("\n"))
        .join("\n\n--- Trang moi ---\n\n");
}


// ── Auth ─────────────────────────────────────────────────────────────────────

_loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    _loginError.classList.add("hidden");

    try {
        const result = await window.electronAPI.callApi("login", {
            email: _loginEmail.value.trim(),
            password: _loginPassword.value
        });
        if (result.success) {
            login(_loginEmail.value.trim(), result.user);
            _loginOverlay.classList.add("hidden");
            _userInfo.classList.remove("hidden");
            _userName.textContent = result.user.name;
            _loadConversations();
        } else {
            _loginError.textContent = result.message || "Dang nhap that bai";
            _loginError.classList.remove("hidden");
        }
    } catch (err) {
        _loginError.textContent = "Loi ket noi: " + (err.message || String(err));
        _loginError.classList.remove("hidden");
    }
});

_logoutBtn.addEventListener("click", () => {
    logout();
    _loginOverlay.classList.remove("hidden");
    _userInfo.classList.add("hidden");
    _loginPassword.value = "";
});


// ── Tab switching ────────────────────────────────────────────────────────────

function _switchTab(tab) {
    state.activeTab = tab;
    _tabHistory.classList.toggle("active", tab === "history");
    _tabChat.classList.toggle("active", tab === "chat");
    _tabConversations.classList.toggle("active", tab === "conversations");
    _historyPanel.classList.toggle("hidden", tab !== "history");
    _chatPanel.classList.toggle("hidden", tab !== "chat");
    _convPanel.classList.toggle("hidden", tab !== "conversations");
}

_tabHistory.addEventListener("click", () => _switchTab("history"));
_tabChat.addEventListener("click", () => _switchTab("chat"));
_tabConversations.addEventListener("click", () => { _switchTab("conversations"); _loadConversations(); });


// ── Chat ─────────────────────────────────────────────────────────────────────

// Mode buttons
document.querySelectorAll(".chat-mode-btn").forEach(btn => {
    btn.addEventListener("click", () => {
        document.querySelectorAll(".chat-mode-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        state.chatMode = btn.dataset.mode;
    });
});

function _renderChatMessages() {
    _chatMessages.innerHTML = "";
    _chatEmpty.classList.toggle("hidden", state.chatMessages.length > 0);

    state.chatMessages.forEach((msg) => {
        const el = document.createElement("div");
        const cls = msg.role === "user" ? "chat-user" :
                    msg.role === "system" ? "chat-system" : "chat-bot";
        el.className = "chat-message " + cls;
        el.textContent = msg.text;
        _chatMessages.appendChild(el);
    });
    _chatMessages.scrollTop = _chatMessages.scrollHeight;
}

async function _sendChatMessage() {
    const text = _chatInput.value.trim();
    if (!text) return;

    addChatMessage("user", text);
    _renderChatMessages();
    _chatInput.value = "";

    // Build messages array for API
    const messages = state.chatMessages
        .filter(m => m.role !== "system")
        .map(m => ({ role: m.role === "user" ? "user" : "assistant", content: m.text }));

    const context = fullDocumentText() || "";

    try {
        const result = await window.electronAPI.chat(messages, context, state.chatMode);
        if (result.error) {
            addChatMessage("bot", "Loi: " + result.error);
        } else if (result.reply) {
            addChatMessage("bot", result.reply);
        }

        // Save message to conversation if one is active
        if (state.conversationId) {
            await window.electronAPI.callApi("add_message", {
                conv_id: state.conversationId, role: "user", content: text
            });
            if (result.reply) {
                await window.electronAPI.callApi("add_message", {
                    conv_id: state.conversationId, role: "assistant", content: result.reply
                });
            }
        }
    } catch (err) {
        addChatMessage("bot", "Loi: " + (err.message || String(err)));
    }
    _renderChatMessages();
}

function _feedDocumentToChat(text) {
    state.chatMessages = [];
    if (text) {
        addChatMessage("system", "Tai lieu da san sang. Hoi bat ky dieu gi ve noi dung.");
    }
    _renderChatMessages();
}

_chatSendBtn.addEventListener("click", _sendChatMessage);
_chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        _sendChatMessage();
    }
});

// Chat token streaming (from stderr PROGRESS)
window.electronAPI.onChatToken((msg) => {
    if (msg.done) return;
    // Append token to last bot message or create new one
    const last = state.chatMessages[state.chatMessages.length - 1];
    if (last && last.role === "bot_streaming") {
        last.text += msg.token;
    } else {
        addChatMessage("bot_streaming", msg.token);
    }
    _renderChatMessages();
    // Convert streaming to final when done
    // (streaming integration TBD — for now we use the full reply from chat())
});

// HACK: convert bot_streaming to bot when done
// The streaming integration will be polished when the PROGRESS protocol is fully wired
setInterval(() => {
    let changed = false;
    state.chatMessages.forEach(m => {
        if (m.role === "bot_streaming") {
            m.role = "bot";
            changed = true;
        }
    });
    if (changed) _renderChatMessages();
}, 500);


// ── Conversations ──────────────────────────────────────────────────────────

async function _loadConversations() {
    if (!state.user) return;
    try {
        const result = await window.electronAPI.callApi("get_conversations", {
            user_email: state.user.email
        });
        state.conversations = result || [];
    } catch {
        state.conversations = [];
    }
    _renderConversations();
}

function _renderConversations() {
    _convList.innerHTML = "";
    _convEmpty.classList.toggle("hidden", state.conversations.length > 0);

    state.conversations.forEach((conv) => {
        const el = document.createElement("div");
        el.className = "conv-entry";
        if (conv.id === state.conversationId) el.classList.add("active");

        const title = conv.title || "Doan chat " + conv.id;
        const date = conv.updated_at ? new Date(conv.updated_at).toLocaleDateString("vi-VN") : "";

        el.innerHTML = `
            <div class="conv-entry-title">${title}</div>
            <div class="conv-entry-meta">
                <span>${conv.mode || ""}</span>
                <span>${date}</span>
            </div>
            <button class="conv-entry-delete" title="Xoa">x</button>`;

        el.addEventListener("click", async (e) => {
            if (e.target.classList.contains("conv-entry-delete")) {
                e.stopPropagation();
                await window.electronAPI.callApi("delete_conversation", { conv_id: conv.id });
                if (state.conversationId === conv.id) {
                    state.conversationId = null;
                    clearChat();
                    _renderChatMessages();
                }
                _loadConversations();
                return;
            }

            // Load conversation
            setConversationId(conv.id);
            state.chatMessages = [];
            try {
                const msgs = await window.electronAPI.callApi("get_conversation_messages", {
                    conv_id: conv.id
                });
                if (msgs) {
                    msgs.forEach(m => addChatMessage(m.role, m.content));
                }
            } catch {}
            _renderChatMessages();
            _switchTab("chat");
            _renderConversations();
        });

        _convList.appendChild(el);
    });
}

_convNewBtn.addEventListener("click", async () => {
    if (!state.user) return;
    const title = "Doan chat " + new Date().toLocaleString("vi-VN");
    try {
        const result = await window.electronAPI.callApi("create_conversation", {
            user_email: state.user.email,
            department: state.user.department || "",
            title: title,
            files_used: state.currentFile ? [state.currentFile.name] : [],
            mode: state.chatMode
        });
        if (result && typeof result === "number") {
            setConversationId(result);
            clearChat();
            _renderChatMessages();
            _switchTab("chat");
            _loadConversations();
            _showToast("Da tao doan chat moi");
        }
    } catch (err) {
        _showToast("Loi tao doan chat: " + (err.message || String(err)));
    }
});


// ── History (recent files) ───────────────────────────────────────────────────

function _loadHistory() {
    try {
        return JSON.parse(localStorage.getItem(HISTORY_KEY)) || [];
    } catch { return []; }
}

function _saveHistory(entries) {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(entries));
}

function _addToHistory(name, pages) {
    const entries = _loadHistory();
    const entry = {
        name,
        date: new Date().toISOString(),
        pageCount: pages.length,
        paraCount: pages.reduce((n, p) => n + p.paragraphs.length, 0),
        pages,
    };
    entries.unshift(entry);
    if (entries.length > HISTORY_MAX) entries.pop();
    _saveHistory(entries);
    _renderHistory();
}

function _deleteHistoryEntry(index) {
    const entries = _loadHistory();
    entries.splice(index, 1);
    _saveHistory(entries);
    _renderHistory();
}

function _renderHistory() {
    const query = document.getElementById("history-search").value.toLowerCase().trim();
    const entries = _loadHistory();
    const filtered = query ? entries.filter(e => e.name.toLowerCase().includes(query)) : entries;
    _historyList.innerHTML = "";
    _historyEmpty.classList.toggle("hidden", entries.length > 0);
    if (entries.length > 0 && !filtered.length) {
        const el = document.createElement("div");
        el.className = "history-empty";
        el.textContent = "Khong tim thay";
        _historyList.appendChild(el);
        return;
    }

    filtered.forEach((entry) => {
        const i = entries.indexOf(entry);
        const el = document.createElement("div");
        el.className = "history-entry";
        el.innerHTML = `
            <div class="history-entry-name" title="${entry.name}">${entry.name}</div>
            <div class="history-entry-meta">
                <span>${entry.pageCount} tr. · ${entry.paraCount} doan</span>
                <span>${new Date(entry.date).toLocaleDateString("vi-VN")}</span>
            </div>
            <button class="history-entry-delete" title="Xoa">x</button>`;

        el.querySelector(".history-entry-delete").addEventListener("click", (e) => {
            e.stopPropagation();
            _deleteHistoryEntry(i);
        });

        el.addEventListener("click", () => {
            if (_submitBtn.disabled) return;
            setPages(entry.pages);
            const text = entry.pages
                .map((p) => p.paragraphs.map((pa) => pa.text).join("\n"))
                .join("\n\n--- Trang moi ---\n\n");
            _resultText.textContent = text || "(Khong tim thay van ban)";
            _detMeta.textContent =
                "LICH SU · " + entry.paraCount + " DOAN · " + entry.pageCount + " TRANG · " + entry.name.toUpperCase();
            setStage("detected");
            _feedDocumentToChat(text);
        });

        _historyList.appendChild(el);
    });
}


// ── Folder Browser ────────────────────────────────────────────────────────────

const _folderPath = document.getElementById("folder-path");
const _folderFileList = document.getElementById("folder-file-list");
const _folderEmpty = document.getElementById("folder-empty");
const _folderRefresh = document.getElementById("folder-refresh");

let _folderFiles = [];

async function _openFolder() {
    const result = await window.electronAPI.selectFolder();
    if (!result) return;
    localStorage.setItem(FOLDER_KEY, result.dir);
    _showFolder(result);
}

function _showFolder(result) {
    _folderFiles = result.files.sort((a, b) => a.name.localeCompare(b.name, "vi"));
    _folderPath.textContent = result.dir;
    _folderPath.classList.remove("hidden");
    _folderRefresh.classList.remove("hidden");
    _renderFolderFiles();
}

function _renderFolderFiles() {
    _folderFileList.innerHTML = "";
    _folderEmpty.classList.toggle("hidden", _folderFiles.length > 0);
    if (!_folderFiles.length) {
        const el = document.createElement("div");
        el.className = "folder-empty";
        el.textContent = "Khong co tep nao";
        _folderFileList.appendChild(el);
        return;
    }
    _folderFiles.forEach(f => {
        const el = document.createElement("div");
        el.className = "folder-file-entry";
        el.textContent = f.name;
        el.title = f.name;
        if (state.currentFile && state.currentFile.path === f.path) {
            el.classList.add("current");
        }
        el.addEventListener("click", () => {
            setFiles([f]);
            _hideStatus();
            _renderFolderFiles();
        });
        _folderFileList.appendChild(el);
    });
}

async function _refreshFolder() {
    const dir = localStorage.getItem(FOLDER_KEY);
    if (!dir) return;
    const result = await window.electronAPI.refreshFolder(dir);
    if (result) _showFolder(result);
}

document.getElementById("folder-choose").addEventListener("click", _openFolder);
_folderPath.addEventListener("click", _openFolder);
_folderRefresh.addEventListener("click", _refreshFolder);


// ── Progress tracking ─────────────────────────────────────────────────────────

const _stageOrder = ["loading", "detect", "layout", "recognize", "correct"];

function _resetProgress() {
    _progressBox.classList.remove("hidden");
    _progressBox.querySelectorAll(".progress-stage").forEach(el => {
        el.classList.remove("active", "done");
    });
}

function _setProgress(stage) {
    if (stage === "done") {
        _progressBox.querySelectorAll(".progress-stage").forEach(el => {
            el.classList.remove("active");
            el.classList.add("done");
        });
        return;
    }
    let found = false;
    for (const s of _stageOrder) {
        const el = _progressBox.querySelector(`[data-stage="${s}"]`);
        if (!el) continue;
        if (s === stage) {
            el.classList.add("active");
            el.classList.remove("done");
            found = true;
        } else if (!found) {
            el.classList.add("done");
            el.classList.remove("active");
        } else {
            el.classList.remove("active", "done");
        }
    }
}


// ── File Selection ────────────────────────────────────────────────────────────

const ALLOWED_EXTS = [".pdf", ".png", ".jpg", ".jpeg"];

function _validateFiles(files) {
    const valid = [];
    for (const f of files) {
        const ext = "." + f.name.split(".").pop().toLowerCase();
        if (ALLOWED_EXTS.includes(ext)) valid.push(f);
    }
    return valid;
}

_dropZone.addEventListener("click", async (e) => {
    e.preventDefault();
    const files = await window.electronAPI.selectFile();
    if (!files || !files.length) return;
    setFiles(files);
    _hideStatus();
});


// ── Drag and Drop ─────────────────────────────────────────────────────────────

_dropZone.addEventListener("dragenter", (e) => {
    e.preventDefault();
    _dropZone.classList.add("dragging");
});

_dropZone.addEventListener("dragover", (e) => { e.preventDefault(); });

_dropZone.addEventListener("dragleave", (e) => {
    if (!_dropZone.contains(e.relatedTarget)) _dropZone.classList.remove("dragging");
});

_dropZone.addEventListener("drop", (e) => {
    e.preventDefault();
    _dropZone.classList.remove("dragging");

    const files = _validateFiles([...e.dataTransfer.files]);
    if (!files.length) {
        _showError("Dinh dang khong ho tro. Chi chap nhan PDF, PNG, JPG.");
        return;
    }

    const withPaths = [];
    for (const f of files) {
        const fp = window.electronAPI.getPathForFile(f);
        if (fp) withPaths.push({ path: fp, name: f.name, size: f.size });
    }
    if (!withPaths.length) {
        _showError("Khong lay duoc duong dan file. Hay dung nut chon file.");
        return;
    }
    setFiles(withPaths);
    _hideStatus();
});


// ── Form Submission ───────────────────────────────────────────────────────────

function _updateQueueLabel() {
    const q = state.fileQueue;
    if (q.length > 1) {
        document.getElementById("submit-label").textContent =
            "Dang doc... (" + (state.queueIndex + 1) + "/" + q.length + ")";
    } else {
        document.getElementById("submit-label").textContent = "Dang doc...";
    }
}

_form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (state.stage === "idle" || !state.fileQueue.length) return;

    _submitBtn.disabled = true;
    _submitBtn.querySelector(".btn-icon").classList.add("hidden");
    _spinner.classList.remove("hidden");
    _hideStatus();
    _detMeta.textContent = "";

    const queue = state.fileQueue;
    let lastData = null;

    for (let i = 0; i < queue.length; i++) {
        state.queueIndex = i;
        setCurrentFile(queue[i]);
        _updateQueueLabel();
        _resetProgress();

        try {
            lastData = await window.electronAPI.ocr(queue[i].path);
            if (lastData.error) throw new Error(lastData.error);
            _addToHistory(queue[i].name, lastData.pages);

            // Save file to DB if logged in
            if (state.loggedIn && state.user) {
                window.electronAPI.callApi("save_uploaded_file", {
                    user_email: state.user.email,
                    department: state.user.department || "",
                    filename: queue[i].name,
                    parsed_text: lastData.text || "",
                    file_size_kb: (queue[i].size || 0) / 1024,
                    conversation_id: state.conversationId
                }).catch(() => {});
            }
        } catch (err) {
            _showError(queue[i].name + ": " + (err.message || String(err)));
        }
    }

    if (lastData && !lastData.error) {
        setPages(lastData.pages);
        _resultText.textContent = lastData.text || "(Khong tim thay van ban)";
        const totalPars = state.pages.reduce((n, p) => n + p.paragraphs.length, 0);
        _detMeta.textContent =
            "DA DOC · " + totalPars + " DOAN · " + state.pages.length + " TRANG · " + queue.length + " TEP";
        setStage("detected");
        _renderFolderFiles();
        _resultSection.scrollIntoView({ behavior: "smooth", block: "center" });
        _feedDocumentToChat(lastData.text || "");
    }

    _submitBtn.disabled = false;
    _spinner.classList.add("hidden");
    _submitBtn.querySelector(".btn-icon").classList.remove("hidden");
    _progressBox.classList.add("hidden");
    document.getElementById("submit-label").textContent = "Doc lai";
});


// ── Action Buttons ────────────────────────────────────────────────────────────

_previewBtn.addEventListener("click", openPreview);

_copyBtn.addEventListener("click", async () => {
    await navigator.clipboard.writeText(_resultText.textContent);
    _showToast("Da sao chep");
});

_downloadBtn.addEventListener("click", () => {
    window.electronAPI.exportDocx(JSON.stringify(state.pages));
});


// ── Init ──────────────────────────────────────────────────────────────────────
setStage("idle");
_renderHistory();
window.electronAPI.onOcrProgress((stage) => _setProgress(stage));
document.getElementById("history-search").addEventListener("input", () => _renderHistory());

// Start with login overlay visible, main UI ready behind it
_loginOverlay.classList.remove("hidden");
_userInfo.classList.add("hidden");

(async () => {
    const lastDir = localStorage.getItem(FOLDER_KEY);
    if (lastDir) {
        const result = await window.electronAPI.refreshFolder(lastDir);
        if (result) _showFolder(result);
    }
})();
