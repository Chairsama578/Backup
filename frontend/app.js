// app.js — event wiring, OCR, chat, auth, conversations.

const _form        = document.getElementById("upload-form");
const _dropZone    = document.getElementById("drop-zone");
const _submitBtn   = document.getElementById("submit-btn");
const _status      = document.getElementById("status");
const _statusText  = document.getElementById("status-text");
const _detMeta     = document.getElementById("detection-meta");
const _resultText  = document.getElementById("result-text");
const _resultSection = document.getElementById("result-section");
const _previewBtn  = document.getElementById("preview-btn");
const _copyBtn     = document.getElementById("copy-btn");
const _downloadBtn = document.getElementById("download-btn");
const _spinner     = document.getElementById("spinner");
const _toast       = document.getElementById("toast");
const _progressBox = document.getElementById("progress-box");
const _historyList = document.getElementById("history-list");
const _historyEmpty = document.getElementById("history-empty");

// Chat elements
const _chatMessages = document.getElementById("chat-messages");
const _chatInput    = document.getElementById("chat-input");
const _chatSendBtn  = document.getElementById("chat-send-btn");
const _chatEmpty    = document.getElementById("chat-empty");
const _chatContext  = document.getElementById("chat-context");
const _chatFoot     = document.getElementById("chat-foot");

// Conversation elements
const _convList   = document.getElementById("conv-list");
const _convEmpty  = document.getElementById("conv-empty");
const _convNewBtn = document.getElementById("conv-new-btn");

// Login elements
const _loginOverlay  = document.getElementById("login-overlay");
const _loginForm     = document.getElementById("login-form");
const _loginError    = document.getElementById("login-error");
const _loginEmail    = document.getElementById("login-email");
const _loginPassword = document.getElementById("login-password");
const _userInfo      = document.getElementById("user-info");
const _userName      = document.getElementById("user-name");
const _logoutBtn     = document.getElementById("logout-btn");

const HISTORY_KEY = "chatboxocr_history";
const HISTORY_MAX = 20;
const FOLDER_KEY  = "chatboxocr_folder";


// ── Helpers ───────────────────────────────────────────────────────────────────

function _hideStatus() { _status.classList.add("hidden"); }
function _showError(msg) {
    _statusText.textContent = "Lỗi: " + msg;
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
        .join("\n\n--- Trang mới ---\n\n");
}


// ── Auth ──────────────────────────────────────────────────────────────────────

_loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    _loginError.classList.add("hidden");

    try {
        const result = await window.electronAPI.callApi("login", {
            email:    _loginEmail.value.trim(),
            password: _loginPassword.value,
        });
        if (result.success) {
            login(_loginEmail.value.trim(), result.user);
            _loginOverlay.classList.add("hidden");
            _userInfo.classList.remove("hidden");
            _userName.textContent = result.user.name;
            _updateSidebarUser(result.user);
            _loadConversations();
        } else {
            _loginError.textContent = result.message || "Đăng nhập thất bại";
            _loginError.classList.remove("hidden");
        }
    } catch (err) {
        _loginError.textContent = "Lỗi kết nối: " + (err.message || String(err));
        _loginError.classList.remove("hidden");
    }
});

document.getElementById("login-trigger").addEventListener("click", () => {
    _loginOverlay.classList.remove("hidden");
});

_logoutBtn.addEventListener("click", () => {
    logout();
    _loginOverlay.classList.remove("hidden");
    _userInfo.classList.add("hidden");
    _loginPassword.value = "";
    _updateSidebarUser(null);
});

function _updateSidebarUser(user) {
    const avatarEl  = document.getElementById("sidebar-avatar");
    const nameEl    = document.getElementById("sidebar-user-name");
    const planEl    = document.getElementById("sidebar-user-plan");
    const triggerEl = document.getElementById("login-trigger");

    if (user) {
        const initials = (user.name || "?").split(" ").map(w => w[0]).join("").toUpperCase().slice(0, 2);
        avatarEl.textContent = initials;
        nameEl.textContent   = user.name || user.email;
        planEl.innerHTML = user.department || user.level || "THÀNH VIÊN";
        if (triggerEl) planEl.innerHTML += ' · <button class="link-btn" id="login-trigger">Đổi TK</button>';
    } else {
        avatarEl.textContent = "?";
        nameEl.textContent   = "Khách";
        planEl.innerHTML = '<button class="link-btn" id="login-trigger">Đăng nhập</button>';
        document.getElementById("login-trigger").addEventListener("click", () => {
            _loginOverlay.classList.remove("hidden");
        });
    }
}


// ── View switching (Scan / Chat) ─────────────────────────────────────────────

const _btnScan    = document.getElementById("btn-scan");
const _btnChat    = document.getElementById("btn-chat");
const _scanView   = document.getElementById("scan-view");
const _chatView   = document.getElementById("chat-view");
const _scanBar    = document.getElementById("scan-action-bar");
const _chatBar    = document.getElementById("chat-action-bar");

function _switchView(view) {
    const isScan = view === "scan";
    _btnScan.classList.toggle("active", isScan);
    _btnChat.classList.toggle("active", !isScan);
    _scanView.classList.toggle("hidden", !isScan);
    _chatView.classList.toggle("hidden", isScan);
    _scanBar.classList.toggle("hidden", !isScan);
    _chatBar.classList.toggle("hidden", isScan);
}

_btnScan.addEventListener("click", () => _switchView("scan"));
_btnChat.addEventListener("click", () => _switchView("chat"));

// Keyboard shortcut 1/2 to switch views
window.addEventListener("keydown", (e) => {
    if (e.target.tagName === "TEXTAREA" || e.target.tagName === "INPUT") return;
    if (e.key === "1") _switchView("scan");
    if (e.key === "2") _switchView("chat");
});


// ── Chat ──────────────────────────────────────────────────────────────────────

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
    if (!state.chatMessages.length) {
        _chatMessages.appendChild(_chatEmpty);
        return;
    }

    state.chatMessages.forEach((msg) => {
        if (msg.role === "system") return;
        const wrap   = document.createElement("div");
        const isUser = msg.role === "user";
        const isBot  = msg.role === "bot" || msg.role === "bot_streaming" || msg.role === "assistant";
        wrap.className = "chat-message " + (isUser ? "chat-user" : isBot ? "chat-bot" : "chat-system");

        const avatar = document.createElement("div");
        avatar.className = "chat-msg-avatar";
        avatar.textContent = isUser ? (state.user ? (state.user.name || "U")[0].toUpperCase() : "U") : isBot ? "◉" : "·";

        const body = document.createElement("div");
        body.className = "chat-msg-body";

        const role = document.createElement("div");
        role.className = "chat-msg-role";
        role.textContent = isUser ? "BẠN" : isBot ? "VIETAIREADER" : "HỆ THỐNG";

        const text = document.createElement("div");
        text.className = "chat-msg-text";
        text.textContent = msg.text;

        body.appendChild(role);
        body.appendChild(text);
        wrap.appendChild(avatar);
        wrap.appendChild(body);
        _chatMessages.appendChild(wrap);
    });

    _chatMessages.scrollTop = _chatMessages.scrollHeight;
}

async function _sendChatMessage() {
    const text = _chatInput.value.trim();
    if (!text) return;

    addChatMessage("user", text);
    _renderChatMessages();
    _chatInput.value = "";

    const messages = state.chatMessages
        .filter(m => m.role !== "system")
        .map(m => ({ role: m.role === "user" ? "user" : "assistant", content: m.text }));

    const context = fullDocumentText() || "";

    try {
        const result = await window.electronAPI.chat(messages, context, state.chatMode);
        if (result.error) {
            addChatMessage("bot", "Lỗi: " + result.error);
        } else if (result.reply) {
            addChatMessage("bot", result.reply);
        }

        if (state.conversationId) {
            await window.electronAPI.callApi("add_message", {
                conv_id: state.conversationId, role: "user", content: text,
            });
            if (result.reply) {
                await window.electronAPI.callApi("add_message", {
                    conv_id: state.conversationId, role: "assistant", content: result.reply,
                });
            }
        }
    } catch (err) {
        addChatMessage("bot", "Lỗi: " + (err.message || String(err)));
    }
    _renderChatMessages();
}

function _feedDocumentToChat(text, filename) {
    state.chatMessages = [];
    const label = filename ? filename.toUpperCase() : "TÀI LIỆU";
    if (_chatContext) _chatContext.textContent = label;
    if (_chatFoot)    _chatFoot.textContent = "CONTEXT: " + label;
    _renderChatMessages();
}

_chatSendBtn.addEventListener("click", _sendChatMessage);
_chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        _sendChatMessage();
    }
});

// Suggestion chips
document.getElementById("chat-chips").querySelectorAll(".chip").forEach(chip => {
    chip.addEventListener("click", () => {
        _chatInput.value = chip.dataset.prompt || chip.textContent.replace("↗", "").trim();
        _chatInput.focus();
    });
});

// Streaming token handler (integration point, not yet fully wired)
window.electronAPI.onChatToken((msg) => {
    if (msg.done) return;
    const last = state.chatMessages[state.chatMessages.length - 1];
    if (last && last.role === "bot_streaming") {
        last.text += msg.token;
    } else {
        addChatMessage("bot_streaming", msg.token);
    }
    _renderChatMessages();
});

setInterval(() => {
    let changed = false;
    state.chatMessages.forEach(m => {
        if (m.role === "bot_streaming") { m.role = "bot"; changed = true; }
    });
    if (changed) _renderChatMessages();
}, 500);


// ── Conversations ─────────────────────────────────────────────────────────────

async function _loadConversations() {
    if (!state.user) return;
    try {
        const result = await window.electronAPI.callApi("get_conversations", {
            user_email: state.user.email,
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
        el.className = "conv-entry" + (conv.id === state.conversationId ? " active" : "");

        const title = conv.title || "Đoạn chat " + conv.id;
        const date  = conv.updated_at ? new Date(conv.updated_at).toLocaleDateString("vi-VN") : "";

        el.innerHTML = `
            <span class="conv-entry-title">${title}</span>
            <span class="conv-entry-meta">${date}</span>
            <button class="conv-entry-delete" title="Xoá">×</button>`;

        el.querySelector(".conv-entry-delete").addEventListener("click", async (evt) => {
            evt.stopPropagation();
            await window.electronAPI.callApi("delete_conversation", { conv_id: conv.id });
            if (state.conversationId === conv.id) { state.conversationId = null; clearChat(); _renderChatMessages(); }
            _loadConversations();
        });

        el.addEventListener("click", async (evt) => {
            if (evt.target.classList.contains("conv-entry-delete")) return;
            setConversationId(conv.id);
            state.chatMessages = [];
            try {
                const msgs = await window.electronAPI.callApi("get_conversation_messages", { conv_id: conv.id });
                if (msgs) msgs.forEach(m => addChatMessage(m.role, m.content));
            } catch {}
            _renderChatMessages();
            _switchView("chat");
            _renderConversations();
        });

        _convList.appendChild(el);
    });
}

_convNewBtn.addEventListener("click", async () => {
    if (!state.user) { _showToast("Vui lòng đăng nhập trước"); return; }
    const title = "Đoạn chat " + new Date().toLocaleString("vi-VN");
    try {
        const result = await window.electronAPI.callApi("create_conversation", {
            user_email:  state.user.email,
            department:  state.user.department || "",
            title,
            files_used:  state.currentFile ? [state.currentFile.name] : [],
            mode:        state.chatMode,
        });
        if (result && typeof result === "number") {
            setConversationId(result);
            clearChat();
            _renderChatMessages();
            _switchView("chat");
            _loadConversations();
            _showToast("Đã tạo đoạn chat mới");
        }
    } catch (err) {
        _showToast("Lỗi tạo đoạn chat: " + (err.message || String(err)));
    }
});

document.getElementById("export-chat-btn").addEventListener("click", () => {
    _showToast("Tính năng xuất chat đang phát triển");
});


// ── History (recent files) ────────────────────────────────────────────────────

function _loadHistory() {
    try { return JSON.parse(localStorage.getItem(HISTORY_KEY)) || []; } catch { return []; }
}

function _saveHistory(entries) {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(entries));
}

function _addToHistory(name, pages) {
    const entries = _loadHistory();
    entries.unshift({
        name,
        date:      new Date().toISOString(),
        pageCount: pages.length,
        paraCount: pages.reduce((n, p) => n + p.paragraphs.length, 0),
        pages,
    });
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
    const query   = document.getElementById("history-search").value.toLowerCase().trim();
    const entries = _loadHistory();
    const filtered = query ? entries.filter(e => e.name.toLowerCase().includes(query)) : entries;

    _historyList.innerHTML = "";
    _historyEmpty.classList.toggle("hidden", entries.length > 0);

    if (entries.length > 0 && !filtered.length) {
        const el = document.createElement("div");
        el.className = "sidebar-empty";
        el.textContent = "Không tìm thấy";
        _historyList.appendChild(el);
        return;
    }

    filtered.forEach((entry) => {
        const i = entries.indexOf(entry);
        const ext = entry.name.split(".").pop().toUpperCase();

        const el = document.createElement("div");
        el.className = "history-entry";
        el.innerHTML = `
            <div class="history-thumb">${ext}</div>
            <div class="history-info">
                <div class="history-entry-name" title="${entry.name}">${entry.name}</div>
                <div class="history-entry-meta">
                    <span>${entry.pageCount}tr.</span>
                    <span>·</span>
                    <span>${entry.paraCount} đoạn</span>
                    <span>·</span>
                    <span>${new Date(entry.date).toLocaleDateString("vi-VN")}</span>
                </div>
            </div>
            <button class="history-entry-delete" title="Xoá">×</button>`;

        el.querySelector(".history-entry-delete").addEventListener("click", (e) => {
            e.stopPropagation();
            _deleteHistoryEntry(i);
        });

        el.addEventListener("click", () => {
            if (_submitBtn.disabled) return;
            setPages(entry.pages);
            const text = entry.pages
                .map((p) => p.paragraphs.map((pa) => pa.text).join("\n"))
                .join("\n\n--- Trang mới ---\n\n");
            _resultText.textContent = text || "(Không tìm thấy văn bản)";
            _detMeta.textContent =
                "LỊCH SỬ · " + entry.paraCount + " ĐOẠN · " + entry.pageCount + " TRANG · " + entry.name.toUpperCase();
            _updateDocHeader(entry.name, entry.pageCount, entry.paraCount);
            setStage("detected");
            document.getElementById("pane-left-label-text").textContent = "VĂN BẢN TRÍCH XUẤT";
            _feedDocumentToChat(text, entry.name);
        });

        _historyList.appendChild(el);
    });
}


// ── Folder Browser ────────────────────────────────────────────────────────────

const _folderPath    = document.getElementById("folder-path");
const _folderFileList = document.getElementById("folder-file-list");
const _folderEmpty   = document.getElementById("folder-empty");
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
        el.className = "sidebar-empty";
        el.textContent = "Không có tệp nào";
        _folderFileList.appendChild(el);
        return;
    }
    _folderFiles.forEach(f => {
        const el = document.createElement("div");
        el.className = "folder-file-entry";
        if (state.currentFile && state.currentFile.path === f.path) el.classList.add("current");
        el.textContent = f.name;
        el.title = f.name;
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


// ── Doc header update ─────────────────────────────────────────────────────────

function _updateDocHeader(filename, pageCount, paraCount) {
    const nameEl = document.getElementById("doc-name");
    const metaEl = document.getElementById("doc-meta");
    if (nameEl) nameEl.textContent = filename || "VietAIReader";
    if (metaEl) {
        let meta = "";
        if (pageCount) meta += pageCount + " TRANG · ";
        if (paraCount) meta += paraCount + " ĐOẠN · ";
        meta += "ĐÃ NHẬN DẠNG";
        const userSpan = document.getElementById("user-info");
        if (userSpan) {
            metaEl.textContent = meta + " · ";
            metaEl.appendChild(userSpan);
        } else {
            metaEl.textContent = meta;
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

// Mini-drop in sidebar: click to open file picker
document.getElementById("mini-drop").addEventListener("click", async () => {
    const files = await window.electronAPI.selectFile();
    if (!files || !files.length) return;
    setFiles(files);
    _hideStatus();
});

// Main dropzone: click to open file picker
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
        _showError("Định dạng không hỗ trợ. Chỉ chấp nhận PDF, PNG, JPG.");
        return;
    }
    const withPaths = [];
    for (const f of files) {
        const fp = window.electronAPI.getPathForFile(f);
        if (fp) withPaths.push({ path: fp, name: f.name, size: f.size });
    }
    if (!withPaths.length) {
        _showError("Không lấy được đường dẫn file.");
        return;
    }
    setFiles(withPaths);
    _hideStatus();
});


// ── Form Submission ───────────────────────────────────────────────────────────

function _updateQueueLabel() {
    const q = state.fileQueue;
    document.getElementById("submit-label").textContent = q.length > 1
        ? "Đang đọc... (" + (state.queueIndex + 1) + "/" + q.length + ")"
        : "Đang đọc...";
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

            if (state.loggedIn && state.user) {
                window.electronAPI.callApi("save_uploaded_file", {
                    user_email:      state.user.email,
                    department:      state.user.department || "",
                    filename:        queue[i].name,
                    parsed_text:     lastData.text || "",
                    file_size_kb:    (queue[i].size || 0) / 1024,
                    conversation_id: state.conversationId,
                }).catch(() => {});
            }
        } catch (err) {
            _showError(queue[i].name + ": " + (err.message || String(err)));
        }
    }

    if (lastData && !lastData.error) {
        setPages(lastData.pages);
        _resultText.textContent = lastData.text || "(Không tìm thấy văn bản)";
        const totalPars = state.pages.reduce((n, p) => n + p.paragraphs.length, 0);
        const meta = "ĐÃ ĐỌC · " + totalPars + " ĐOẠN · " + state.pages.length + " TRANG · " + queue.length + " TỆP";
        _detMeta.textContent = meta;
        _updateDocHeader(queue[queue.length - 1].name, state.pages.length, totalPars);
        setStage("detected");
        document.getElementById("pane-left-label-text").textContent = "VĂN BẢN TRÍCH XUẤT";
        _renderFolderFiles();
        _feedDocumentToChat(lastData.text || "", queue[queue.length - 1].name);
    }

    _submitBtn.disabled = false;
    _spinner.classList.add("hidden");
    _submitBtn.querySelector(".btn-icon").classList.remove("hidden");
    _progressBox.classList.add("hidden");
    document.getElementById("submit-label").textContent = "Đọc lại";
});


// ── Action Buttons ────────────────────────────────────────────────────────────

_previewBtn.addEventListener("click", openPreview);

_copyBtn.addEventListener("click", async () => {
    await navigator.clipboard.writeText(_resultText.textContent);
    _showToast("Đã sao chép");
});

_downloadBtn.addEventListener("click", () => {
    window.electronAPI.exportDocx(JSON.stringify(state.pages));
});


// ── Theme toggle ──────────────────────────────────────────────────────────────

document.getElementById("theme-toggle").addEventListener("click", () => {
    const app = document.getElementById("app");
    const isLight = app.classList.toggle("light");
    document.getElementById("theme-toggle").textContent = isLight ? "☀" : "☾";
});


// ── Init ──────────────────────────────────────────────────────────────────────

setStage("idle");
_renderHistory();
window.electronAPI.onOcrProgress((stage) => _setProgress(stage));
document.getElementById("history-search").addEventListener("input", () => _renderHistory());

// Show login overlay on start
_loginOverlay.classList.remove("hidden");
_userInfo.classList.add("hidden");

(async () => {
    const lastDir = localStorage.getItem(FOLDER_KEY);
    if (lastDir) {
        const result = await window.electronAPI.refreshFolder(lastDir);
        if (result) _showFolder(result);
    }
})();
