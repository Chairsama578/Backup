// preview.js — modal: render, canvas drawing, click-to-highlight, navigation.

const _modal           = document.getElementById("preview-modal");
const _modalCanvas     = document.getElementById("modal-canvas");
const _modalTextList   = document.getElementById("modal-text-list");
const _modalCloseBtn   = document.getElementById("modal-close-btn");
const _modalSaveBtn    = document.getElementById("modal-save-btn");
const _modalPageNav    = document.getElementById("modal-page-nav");
const _modalPageInfo   = document.getElementById("modal-page-info");
const _modalPrevBtn    = document.getElementById("modal-prev-page");
const _modalNextBtn    = document.getElementById("modal-next-page");
const _modalFilenameEl = document.getElementById("modal-filename");
const _modalCaptionEl  = document.getElementById("modal-caption");
const _modalFooterInfo = document.getElementById("modal-footer-info");

function openPreview() {
    if (!state.pages.length) return;
    state.pageIndex = 0;
    _modalFilenameEl.textContent = state.currentFile?.name || "—";
    _modalCaptionEl.textContent =
        `ĐÃ ĐỌC · ${_totalParagraphs()} ĐOẠN · ${state.pages.length} TRANG`;
    _modal.classList.remove("hidden");
    renderPage();
}

function closePreview() {
    _modal.classList.add("hidden");
}

function renderPage() {
    const page  = state.pages[state.pageIndex];
    if (!page) return;

    _updatePageNav();
    _loadCanvas(page);
    _buildTextList(page);
}

function _updatePageNav() {
    const total = state.pages.length;
    if (total > 1) {
        _modalPageNav.classList.remove("hidden");
        _modalPageInfo.textContent = `TRANG ${state.pageIndex + 1} / ${total}`;
        _modalPrevBtn.disabled = state.pageIndex === 0;
        _modalNextBtn.disabled = state.pageIndex === total - 1;
    } else {
        _modalPageNav.classList.add("hidden");
    }
    _modalFooterInfo.textContent = total > 1 ? `${state.pageIndex + 1} / ${total}` : "1 / 1";
}

function _loadCanvas(page) {
    const img = new Image();
    img.onload = () => {
        _drawImageWithBoxes(_modalCanvas, img, page.paragraphs.map((p) => p.box));
        _attachCanvasClicks(page);
    };
    img.src = _pageImageUrl(page);
}

function _buildTextList(page) {
    _modalTextList.innerHTML = "";
    page.paragraphs.forEach((paragraph, i) => {
        const block = document.createElement("div");
        block.className = "paragraph-block";
        block.dataset.index = i;

        const dot = document.createElement("span");
        dot.className = "unsaved-dot";
        block.appendChild(dot);

        const textarea = document.createElement("textarea");
        textarea.value = paragraph.text;
        textarea.rows = Math.max(1, paragraph.text.split("\n").length);
        textarea.addEventListener("input", () => {
            page.paragraphs[i].text = textarea.value;
            block.classList.add("dirty");
        });
        block.appendChild(textarea);

        block.addEventListener("click", () => _highlightParagraph(i));
        _modalTextList.appendChild(block);
    });
}

function _drawImageWithBoxes(canvas, img, boxes) {
    canvas.width  = img.naturalWidth;
    canvas.height = img.naturalHeight;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0);

    const lineWidth = Math.max(2, Math.round(img.naturalWidth / 600));
    ctx.strokeStyle = "#f4c87a";
    ctx.lineWidth = lineWidth;
    ctx.setLineDash([lineWidth * 3, lineWidth * 2]);

    for (const polygon of boxes) {
        ctx.beginPath();
        ctx.moveTo(polygon[0][0], polygon[0][1]);
        for (let i = 1; i < polygon.length; i++) ctx.lineTo(polygon[i][0], polygon[i][1]);
        ctx.closePath();
        ctx.stroke();
    }
}

function _attachCanvasClicks(page) {
    _modalCanvas.onclick = (e) => {
        const rect   = _modalCanvas.getBoundingClientRect();
        const scaleX = _modalCanvas.width  / rect.width;
        const scaleY = _modalCanvas.height / rect.height;
        const x = (e.clientX - rect.left) * scaleX;
        const y = (e.clientY - rect.top)  * scaleY;

        for (let i = 0; i < page.paragraphs.length; i++) {
            const [x1, y1, x2, y2] = _polygonBounds(page.paragraphs[i].box);
            if (x >= x1 && x <= x2 && y >= y1 && y <= y2) {
                _highlightParagraph(i);
                return;
            }
        }
    };
}

function _highlightParagraph(index) {
    _modalTextList.querySelectorAll(".paragraph-block").forEach((b) => b.classList.remove("active"));
    const target = _modalTextList.querySelector(`.paragraph-block[data-index="${index}"]`);
    if (target) {
        target.classList.add("active");
        target.scrollIntoView({ behavior: "smooth", block: "center" });
        target.querySelector("textarea")?.focus();
    }
}

function _pageImageUrl(page) {
    if (page.image) return page.image;
    return `file://${state.currentFile.path.replace(/\\/g, "/")}`;
}

function _polygonBounds(polygon) {
    const xs = polygon.map((p) => p[0]);
    const ys = polygon.map((p) => p[1]);
    return [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
}

function _totalParagraphs() {
    return state.pages.reduce((n, p) => n + p.paragraphs.length, 0);
}

// ── Modal event listeners ─────────────────────────────────────────────────────

_modalCloseBtn.addEventListener("click", closePreview);

_modalPrevBtn.addEventListener("click", () => {
    if (state.pageIndex > 0) { state.pageIndex--; renderPage(); }
});

_modalNextBtn.addEventListener("click", () => {
    if (state.pageIndex < state.pages.length - 1) { state.pageIndex++; renderPage(); }
});

_modalSaveBtn.addEventListener("click", () => _downloadDocx());

document.addEventListener("keydown", (e) => {
    if (_modal.classList.contains("hidden")) return;
    if (e.key === "Escape")     closePreview();
    if (e.key === "ArrowLeft")  _modalPrevBtn.click();
    if (e.key === "ArrowRight") _modalNextBtn.click();
});

function _downloadDocx() {
    window.electronAPI.exportDocx(JSON.stringify(state.pages));
}
