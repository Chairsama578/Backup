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
const _chatFileInput = document.getElementById("chat-file-input");
const _chatAttachBtn = document.getElementById("chat-attach-btn");
const _chatAttachmentPreview = document.getElementById("chat-attachment-preview");
const _attachmentName = document.getElementById("attachment-name");
const _attachmentRemove = document.getElementById("attachment-remove");

let _attachedFile = null;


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

const ALLOWED_EXTS = [".pdf", ".png", ".jpg", ".jpeg", ".docx", ".xlsx", ".xls", ".csv", ".pptx", ".txt"];
const _chatModelSelect = document.getElementById("chat-model-select");
const _chatStyleSelect = document.getElementById("chat-style-select");

// Session Files Modal elements
const _sessionFilesModal     = document.getElementById("session-files-modal");
const _sessionFilesList      = document.getElementById("session-files-list");
const _sessionFilesEmpty     = document.getElementById("session-files-empty");
const _sessionFilesConvTitle = document.getElementById("session-files-conv-title");
const _sessionFilesClose     = document.getElementById("session-files-close");
const _sessionFilesDone      = document.getElementById("session-files-done");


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

function _showLogin() {
    _loginOverlay.classList.remove("hidden");
}

function _handleLogout() {
    logout();
    _loginOverlay.classList.remove("hidden");
    _userInfo.classList.add("hidden");
    _loginPassword.value = "";
    _updateSidebarUser(null);
    _renderConversations();
}

document.getElementById("login-trigger").addEventListener("click", _showLogin);

_logoutBtn.addEventListener("click", _handleLogout);

function _updateSidebarUser(user) {
    const avatarEl  = document.getElementById("sidebar-avatar");
    const nameEl    = document.getElementById("sidebar-user-name");
    const planEl    = document.getElementById("sidebar-user-plan");

    if (user) {
        const initials = (user.name || "?").split(" ").map(w => w[0]).join("").toUpperCase().slice(0, 2);
        avatarEl.textContent = initials;
        nameEl.textContent   = user.name || user.email;
        planEl.innerHTML = (user.department || user.level || "THÀNH VIÊN") + 
                          ' · <button class="link-btn" id="switch-account-trigger">Đổi TK</button>';
        
        const switchBtn = document.getElementById("switch-account-trigger");
        if (switchBtn) switchBtn.addEventListener("click", _handleLogout);
    } else {
        avatarEl.textContent = "?";
        nameEl.textContent   = "Khách";
        planEl.innerHTML = '<button class="link-btn" id="login-trigger">Đăng nhập</button>';
        
        const loginBtn = document.getElementById("login-trigger");
        if (loginBtn) loginBtn.addEventListener("click", _showLogin);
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

async function _loadModels() {
    try {
        const models = await window.electronAPI.callApi("list_models");
        if (models && models.length) {
            _chatModelSelect.innerHTML = "";
            models.forEach(m => {
                const opt = document.createElement("option");
                opt.value = m;
                opt.textContent = m;
                _chatModelSelect.appendChild(opt);
            });
        }
    } catch (err) {
        console.error("Lỗi tải danh sách model:", err);
    }
}

_chatAttachBtn.addEventListener("click", () => _chatFileInput.click());

_chatFileInput.addEventListener("change", async (e) => {
    const file = e.target.files[0];
    if (!file) return;

    const ext = "." + file.name.split(".").pop().toLowerCase();
    if (!ALLOWED_EXTS.includes(ext)) {
        _showToast("Định dạng không hỗ trợ");
        _chatFileInput.value = "";
        return;
    }

    const path = window.electronAPI.getPathForFile(file);
    if (!path) {
        _showToast("Không lấy được đường dẫn tệp");
        _chatFileInput.value = "";
        return;
    }

    _attachedFile = { path, name: file.name, size: file.size };
    _attachmentName.textContent = file.name;
    _chatAttachmentPreview.classList.remove("hidden");
    _chatInput.focus();
});

_attachmentRemove.addEventListener("click", () => {
    _attachedFile = null;
    _chatFileInput.value = "";
    _chatAttachmentPreview.classList.add("hidden");
});

async function _createConversation(mode) {
    if (!state.user) { _showToast("Vui lòng đăng nhập trước"); return; }
    const targetMode = mode || state.chatMode;
    const title = targetMode + " - " + new Date().toLocaleString("vi-VN");
    try {
        const result = await window.electronAPI.callApi("create_conversation", {
            user_email:  state.user.email,
            department:  state.user.department || "",
            title,
            files_used:  state.currentFile ? [state.currentFile.name] : [],
            mode:        targetMode,
        });
        if (result && typeof result === "number") {
            setConversationId(result);
            state.chatMessages = [];
            _renderChatMessages();
            _switchView("chat");
            _loadConversations();
            _showToast("Đã tạo đoạn chat " + targetMode);
        }
    } catch (err) {
        _showToast("Lỗi tạo đoạn chat: " + (err.message || String(err)));
    }
}

document.querySelectorAll(".chat-mode-btn").forEach(btn => {
    btn.addEventListener("click", () => {
        const newMode = btn.dataset.mode;
        if (state.chatMode === newMode) return;

        document.querySelectorAll(".chat-mode-btn").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        state.chatMode = newMode;
        
        // Clear active conversation state when switching mode manually
        setConversationId(null);
        state.chatMessages = [];
        _renderChatMessages();
        
        // Filter conversations UI immediately
        _renderConversations();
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
        const isStreaming = msg.role === "bot_streaming";
        
        wrap.className = "chat-message " + (isUser ? "chat-user" : isBot ? "chat-bot" : "chat-system");

        const avatar = document.createElement("div");
        avatar.className = "chat-msg-avatar";
        avatar.textContent = isUser ? (state.user ? (state.user.name || "U")[0].toUpperCase() : "U") : isBot ? "◉" : "·";

        const body = document.createElement("div");
        body.className = "chat-msg-body";

        const role = document.createElement("div");
        role.className = "chat-msg-role";
        role.textContent = isUser ? "BẠN" : isBot ? "VIETAIREADER" : "HỆ THỐNG";

        const textEl = document.createElement("div");
        textEl.className = "chat-msg-text";
        
        if (isUser) {
            textEl.textContent = msg.text;
        } else if (isBot) {
            if (isStreaming && !msg.text) {
                // Thinking indicator
                const thinking = document.createElement("div");
                thinking.className = "thinking";
                thinking.innerHTML = "<span></span><span></span><span></span>";
                textEl.appendChild(thinking);
            } else {
                // Markdown rendering
                try {
                    const rawHtml = marked.parse(msg.text || "");
                    const cleanHtml = DOMPurify.sanitize(rawHtml);
                    textEl.innerHTML = cleanHtml;
                } catch (e) {
                    textEl.textContent = msg.text;
                }
            }

            // Actions for bot messages
            if (!isStreaming) {
                const actions = document.createElement("div");
                actions.className = "chat-msg-actions";
                
                const copyBtn = document.createElement("button");
                copyBtn.className = "chat-msg-btn";
                copyBtn.title = "Sao chép";
                copyBtn.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2"></rect><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"></path></svg>`;
                copyBtn.addEventListener("click", () => {
                    navigator.clipboard.writeText(msg.text);
                    _showToast("Đã sao chép tin nhắn");
                });
                
                actions.appendChild(copyBtn);
                body.appendChild(actions);
            }
        } else {
            textEl.textContent = msg.text;
        }

        body.appendChild(role);
        body.appendChild(textEl);
        wrap.appendChild(avatar);
        wrap.appendChild(body);
        _chatMessages.appendChild(wrap);
    });

    _chatMessages.scrollTop = _chatMessages.scrollHeight;
}

async function _sendChatMessage() {
    const text = _chatInput.value.trim();
    if (!text && !_attachedFile) return;

    // Ensure conversation exists before sending
    if (!state.conversationId) {
        if (!state.user) { _showToast("Vui lòng đăng nhập để chat"); return; }
        await _createConversation(state.chatMode);
        // _createConversation sets state.conversationId and refreshes UI
    }

    let attachedContext = "";
    let displayText = text;

    if (_attachedFile) {
        if (!text) displayText = `Đã đính kèm tệp: ${_attachedFile.name}`;
        else displayText = `${text}\n\n[Tệp đính kèm: ${_attachedFile.name}]`;
        
        _showToast("Đang phân tích tệp...");
        try {
            const parseResult = await window.electronAPI.callApi("parse_document", {
                file_path: _attachedFile.path,
                filename: _attachedFile.name
            });
            if (parseResult && parseResult.success) {
                attachedContext = parseResult.text;
                if (!attachedContext || attachedContext.trim() === "") {
                    _showToast("Cảnh báo: Tệp không có nội dung văn bản");
                }
                
                // [NEW] Persist the attached file in the database and link to conversation
                if (state.loggedIn && state.user && state.conversationId) {
                    await window.electronAPI.callApi("save_uploaded_file", {
                        user_email:      state.user.email,
                        department:      state.user.department || "",
                        filename:        _attachedFile.name,
                        parsed_text:     attachedContext || "",
                        file_size_kb:    (_attachedFile.size || 0) / 1024,
                        conversation_id: state.conversationId,
                    });
                    console.log("[Chat] Attached file persisted and linked to conv:", state.conversationId);
                }
            } else {
                const errMsg = parseResult ? parseResult.error : "Không có phản hồi từ hệ thống";
                addChatMessage("bot", "Lỗi phân tích tệp: " + errMsg);
                _renderChatMessages();
                return;
            }
        } catch (err) {
            addChatMessage("bot", "Lỗi kết nối khi xử lý tệp: " + err.message);
            _renderChatMessages();
            return;
        }
    }

    addChatMessage("user", displayText);
    _renderChatMessages();
    _chatInput.value = "";
    
    // Reset attachment
    const currentAttachment = _attachedFile;
    _attachedFile = null;
    _chatFileInput.value = "";
    _chatAttachmentPreview.classList.add("hidden");

    const messages = state.chatMessages
        .filter(m => m.role !== "system" && m.role !== "bot_streaming")
        .map(m => ({ role: m.role === "user" ? "user" : "assistant", content: m.text }));

    // Inject presentation style instruction
    const style = _chatStyleSelect ? _chatStyleSelect.value : "default";
    if (style !== "default") {
        let styleNote = "";
        if (style === "table")      styleNote = "Hãy trình bày câu trả lời dưới dạng BẢNG BIỂU (Markdown table) nếu có dữ liệu phù hợp.";
        if (style === "bullets")    styleNote = "Hãy trình bày câu trả lời dưới dạng DANH SÁCH Ý CHÍNH (Bullet points), ngắn gọn, súc tích.";
        if (style === "detail")     styleNote = "Hãy PHÂN TÍCH CHI TIẾT, giải thích kỹ lưỡng các khía cạnh và cung cấp dẫn chứng từ tài liệu.";
        if (style === "comparison") styleNote = "Hãy thực hiện SO SÁNH ĐỐI CHIẾU các thông tin liên quan trong tài liệu.";
        
        if (messages.length > 0) {
            messages[messages.length - 1].content += `\n\n[GHI CHÚ VỀ TRÌNH BÀY: ${styleNote}]`;
        }
    }

    // Context Priority: 1. Current attachment, 2. Session Context (persisted), 3. Current OCR Result
    const context = attachedContext || state.sessionContext || _fullText() || "";
    const modelName = _chatModelSelect.value;

    try {
        const result = await window.electronAPI.chat(messages, context, state.chatMode, modelName, state.conversationId);
        if (result.error) {
            addChatMessage("bot", "Lỗi: " + result.error);
        } else if (result.reply) {
            addChatMessage("bot", result.reply);
        }

        if (state.conversationId) {
            console.log("[Chat] Saving message to conv_id:", state.conversationId);
            await window.electronAPI.callApi("add_message", {
                conv_id: state.conversationId, role: "user", content: displayText,
            });
            if (result.reply) {
                await window.electronAPI.callApi("add_message", {
                    conv_id: state.conversationId, role: "assistant", content: result.reply,
                });
            }
            // If this was the first message, refresh conversations to show title/meta
            if (messages.length <= 1) _loadConversations();
        }
    } catch (err) {
        addChatMessage("bot", "Lỗi: " + (err.message || String(err)));
    }
    _renderChatMessages();
}

function _feedDocumentToChat(text, filename) {
    state.chatMessages = [];
    state.sessionContext = text;
    state.sessionContextName = filename;
    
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

// Streaming token handler
window.electronAPI.onChatToken((msg) => {
    const last = state.chatMessages[state.chatMessages.length - 1];
    
    if (msg.done) {
        if (last && last.role === "bot_streaming") {
            last.role = "bot";
            _renderChatMessages();
        }
        return;
    }

    if (last && last.role === "bot_streaming") {
        last.text += msg.token;
    } else {
        addChatMessage("bot_streaming", msg.token);
    }
    _renderChatMessages();
});


function _renderConversations() {
    _convList.innerHTML = "";
    const filtered = state.conversations.filter(c => (c.mode || "RAG") === state.chatMode);
    _convEmpty.classList.toggle("hidden", filtered.length > 0);

    filtered.forEach((conv) => {
        const el = document.createElement("div");
        el.className = "conv-entry" + (conv.id === state.conversationId ? " active" : "");

        const title = conv.title || "Đoạn chat " + conv.id;
        const date  = conv.updated_at ? new Date(conv.updated_at).toLocaleDateString("vi-VN") : "";

        el.innerHTML = `
            <div class="conv-entry-title" title="Double click để đổi tên">${title}</div>
            <span class="conv-entry-meta">${date}</span>
            <div class="conv-entry-actions">
                <button class="conv-entry-files" title="Xem file">📁</button>
                <button class="conv-entry-delete" title="Xoá">×</button>
            </div>`;

        const titleEl = el.querySelector(".conv-entry-title");
        titleEl.addEventListener("dblclick", async (evt) => {
            evt.stopPropagation();
            const newTitle = prompt("Nhập tiêu đề mới:", title);
            if (newTitle && newTitle !== title) {
                await window.electronAPI.callApi("rename_conversation", { conv_id: conv.id, title: newTitle });
                _loadConversations();
            }
        });

        el.querySelector(".conv-entry-files").addEventListener("click", (evt) => {
            evt.stopPropagation();
            _openSessionFiles(conv.id, title);
        });

        el.querySelector(".conv-entry-delete").addEventListener("click", async (evt) => {
            evt.stopPropagation();
            if (confirm(`Bạn có chắc muốn xoá đoạn chat "${title}"? Tất cả tệp liên quan cũng sẽ bị xoá.`)) {
                await window.electronAPI.callApi("delete_conversation", { conv_id: conv.id });
                if (state.conversationId === conv.id) { 
                    setConversationId(null); 
                    state.chatMessages = []; 
                    _renderChatMessages(); 
                }
                _loadConversations();
            }
        });

        el.addEventListener("click", async (evt) => {
            // Prevent click if clicking action buttons
            if (evt.target.closest(".conv-entry-actions") || 
                (evt.target.classList.contains("conv-entry-title") && evt.detail > 1)) {
                return;
            }
            
            console.log("Loading conversation:", conv.id, "Mode:", conv.mode);
            _showToast("Đang tải cuộc hội thoại...");

            setConversationId(conv.id);
            state.chatMessages = [];

            // 1. Sync chat mode visually and in state
            if (conv.mode && conv.mode !== state.chatMode) {
                state.chatMode = conv.mode;
                document.querySelectorAll(".chat-mode-btn").forEach(btn => {
                    btn.classList.toggle("active", btn.dataset.mode === conv.mode);
                });
            }

            // 2. Try to load file context if available
            let docName = "";
            let docText = "";
            
            // Fetch session files to use the most recent one as context
            try {
                const sessionFiles = await window.electronAPI.callApi("get_conversation_files", { conv_id: conv.id });
                if (sessionFiles && sessionFiles.length > 0) {
                    const latestFile = sessionFiles[0];
                    docName = latestFile.filename;
                    
                    const dbText = await window.electronAPI.callApi("get_file_text", {
                        file_id: latestFile.id,
                        user_email: state.user.email
                    });
                    if (dbText) {
                        docText = dbText;
                        state.sessionContext = docText; // CRITICAL: Persist for subsequent questions
                        state.sessionContextName = docName;
                        
                        _resultText.textContent = docText;
                        _detMeta.textContent = `SESSION · ${docName.toUpperCase()}`;
                        _updateDocHeader(docName, null, null);
                        setStage("detected");
                        document.getElementById("pane-left-label-text").textContent = "VĂN BẢN TỪ PHIÊN CHAT";
                    }
                }
            } catch (e) {
                console.error("Error loading session files:", e);
            }
            
            // 3. Update chat labels
            const label = docName || state.sessionContextName || "TÀI LIỆU";
            const labelUpper = label.toUpperCase();
            if (_chatContext) _chatContext.textContent = labelUpper;
            if (_chatFoot)    _chatFoot.textContent = "CONTEXT: " + labelUpper;

            // 4. Fetch and render messages
            try {
                const msgs = await window.electronAPI.callApi("get_conversation_messages", { conv_id: conv.id });
                if (msgs && Array.isArray(msgs)) {
                    msgs.forEach(m => addChatMessage(m.role, m.content));
                }
            } catch (err) {
                console.error("Error loading messages:", err);
                _showToast("Không thể tải tin nhắn");
            }
            
            _renderChatMessages();
            _switchView("chat");

            // 5. Update active state in UI
            document.querySelectorAll(".conv-entry").forEach(entryEl => {
                entryEl.classList.remove("active");
            });
            el.classList.add("active");
        });

        _convList.appendChild(el);
    });
}

// ── Session Files Modal Logic ────────────────────────────────────────────────

async function _openSessionFiles(convId, convTitle) {
    _sessionFilesConvTitle.textContent = convTitle;
    _sessionFilesModal.classList.remove("hidden");
    _sessionFilesList.innerHTML = "";
    _sessionFilesEmpty.classList.add("hidden");

    try {
        const files = await window.electronAPI.callApi("get_conversation_files", { conv_id: convId });
        _renderSessionFiles(files, convId);
    } catch (err) {
        _showToast("Lỗi tải danh sách tệp");
    }
}

function _renderSessionFiles(files, convId) {
    _sessionFilesList.innerHTML = "";
    if (!files || files.length === 0) {
        _sessionFilesEmpty.classList.remove("hidden");
        return;
    }
    _sessionFilesEmpty.classList.add("hidden");

    files.forEach(file => {
        const ext = file.filename.split(".").pop().toUpperCase();
        const el = document.createElement("div");
        el.className = "history-entry";
        el.innerHTML = `
            <div class="history-thumb">${ext}</div>
            <div class="history-info">
                <div class="history-entry-name">${file.filename}</div>
                <div class="history-entry-meta">
                    <span>${Math.round(file.file_size_kb)} KB</span>
                    <span>·</span>
                    <span>${new Date(file.uploaded_at).toLocaleString("vi-VN")}</span>
                </div>
            </div>
            <div class="history-actions" style="display:flex; gap:4px; margin-left:auto; opacity:1">
                <button class="kb-file-view" title="Xem nội dung">🔍</button>
                <button class="history-entry-delete" title="Xoá khỏi session">×</button>
            </div>`;

        el.querySelector(".kb-file-view").addEventListener("click", async () => {
            const text = await window.electronAPI.callApi("get_file_text", {
                file_id: file.id,
                user_email: state.user.email
            });
            if (text) {
                _resultText.textContent = text;
                setStage("detected");
                _updateDocHeader(file.filename, null, null);
                _switchView("scan");
                _sessionFilesModal.classList.add("hidden");
            }
        });

        el.querySelector(".history-entry-delete").addEventListener("click", async () => {
            if (confirm(`Xoá tệp "${file.filename}" khỏi đoạn chat này?`)) {
                await window.electronAPI.callApi("delete_file", {
                    file_id: file.id,
                    user_email: state.user.email
                });
                const updated = await window.electronAPI.callApi("get_conversation_files", { conv_id: convId });
                _renderSessionFiles(updated, convId);
            }
        });

        _sessionFilesList.appendChild(el);
    });
}

_sessionFilesClose.addEventListener("click", () => _sessionFilesModal.classList.add("hidden"));
_sessionFilesDone.addEventListener("click", () => _sessionFilesModal.classList.add("hidden"));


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
            state.chatMessages = [];
            _renderChatMessages();
            _switchView("chat");
            _loadConversations();
            _showToast("Đã tạo đoạn chat mới");
        }
    } catch (err) {
        _showToast("Lỗi tạo đoạn chat: " + (err.message || String(err)));
    }
});

document.getElementById("export-chat-btn").addEventListener("click", async () => {
    if (!state.chatMessages.length) {
        _showToast("Không có tin nhắn để xuất");
        return;
    }
    _showToast("Đang xuất chat...");
    const messages = state.chatMessages
        .filter(m => m.role !== "system" && m.role !== "bot_streaming")
        .map(m => ({ role: m.role, text: m.text }));

    try {
        const result = await window.electronAPI.exportChatDocx(JSON.stringify(messages));
        if (result && result.success) {
            _showToast("Đã xuất chat thành công");
        }
    } catch (err) {
        _showToast("Lỗi xuất chat: " + err.message);
    }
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

        el.addEventListener("click", async () => {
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
            
            // Try to find last conversation for this file
            let foundConv = null;
            if (state.conversations && state.conversations.length > 0) {
                foundConv = state.conversations.find(c => {
                    try {
                        const files = typeof c.files_used === "string" ? JSON.parse(c.files_used) : c.files_used;
                        return files && files.includes(entry.name);
                    } catch { return false; }
                });
            }

            if (foundConv) {
                setConversationId(foundConv.id);
                state.chatMessages = [];
                // Update labels
                const label = entry.name.toUpperCase();
                if (_chatContext) _chatContext.textContent = label;
                if (_chatFoot)    _chatFoot.textContent = "CONTEXT: " + label;

                // Sync chat mode
                if (foundConv.mode && foundConv.mode !== state.chatMode) {
                    state.chatMode = foundConv.mode;
                    document.querySelectorAll(".chat-mode-btn").forEach(btn => {
                        btn.classList.toggle("active", btn.dataset.mode === foundConv.mode);
                    });
                }

                try {
                    const msgs = await window.electronAPI.callApi("get_conversation_messages", { conv_id: foundConv.id });
                    if (msgs) msgs.forEach(m => addChatMessage(m.role, m.content));
                } catch {}
                _renderChatMessages();
                _switchView("chat");
                _renderConversations();
            } else {
                _feedDocumentToChat(text, entry.name);
            }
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
        _showError("Định dạng không hỗ trợ. Chấp nhận PDF, JPG, PNG, DOCX, XLSX.");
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

        // If a conversation is active, refresh the session files list in case the modal is open
        if (state.conversationId && !_sessionFilesModal.classList.contains("hidden")) {
            _openSessionFiles(state.conversationId, state.conversations.find(c => c.id === state.conversationId)?.title || "Current Chat");
        }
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
    _loadModels();
    const lastDir = localStorage.getItem(FOLDER_KEY);
    if (lastDir) {
        const result = await window.electronAPI.refreshFolder(lastDir);
        if (result) _showFolder(result);
    }
})();
