'use strict';

const { app, BrowserWindow, Menu, ipcMain, dialog, globalShortcut } = require('electron');
const { spawn } = require('child_process');
const path = require('path');
const os = require('os');
const readline = require('readline');

let mainWindow = null;
let sidecar = null;
const pending = new Map();
let nextId = 1;

// ── Sidecar ───────────────────────────────────────────────────────────────────

function sidecarCommand() {
    if (!app.isPackaged) {
        const python = process.platform === 'win32'
            ? path.join(__dirname, '..', 'venv', 'Scripts', 'python.exe')
            : path.join(__dirname, '..', 'venv', 'bin', 'python');
        return {
            cmd: python,
            args: ['-m', 'backend.sidecar'],
            cwd: path.join(__dirname, '..'),
        };
    }
    const exe = process.platform === 'win32' ? 'sidecar.exe' : 'sidecar';
    return {
        cmd: path.join(process.resourcesPath, 'sidecar', exe),
        args: [],
        cwd: path.join(process.resourcesPath, 'sidecar'),
    };
}

function startSidecar() {
    const { cmd, args, cwd } = sidecarCommand();
    sidecar = spawn(cmd, args, { cwd, stdio: ['pipe', 'pipe', 'pipe'] });

    readline.createInterface({ input: sidecar.stdout }).on('line', (line) => {
        try {
            const msg = JSON.parse(line);
            const p = pending.get(msg.id);
            if (!p) return;
            pending.delete(msg.id);
            msg.error ? p.reject(new Error(msg.error)) : p.resolve(msg.result);
        } catch { /* ignore malformed lines */ }
    });

    sidecar.stderr.on('data', (d) => {
        const str = d.toString();
        // OCR progress: "PROGRESS:detect"
        if (str.startsWith('PROGRESS:')) {
            const payload = str.slice(9).trim();
            // Chat streaming: JSON after "PROGRESS:" prefix
            try {
                const msg = JSON.parse(payload);
                if (msg.type === 'PROGRESS' && msg.stage === 'chat_token') {
                    if (mainWindow && !mainWindow.isDestroyed()) {
                        mainWindow.webContents.send('chat-token', msg);
                    }
                    return;
                }
            } catch {}
            // OCR stage update: simple string
            if (mainWindow && !mainWindow.isDestroyed()) {
                mainWindow.webContents.send('ocr-progress', payload);
            }
            return;
        }
        process.stderr.write('[sidecar] ' + d);
    });
    sidecar.on('exit', (code) => {
        console.log(`[sidecar] exited (${code})`);
        // Reject all pending calls when sidecar dies
        for (const [id, p] of pending) {
            pending.delete(id);
            p.reject(new Error(`Sidecar exited (code ${code}). Check that Python venv is set up: python -m venv venv && venv\\Scripts\\pip install -r requirements.txt`));
        }
    });
    sidecar.on('error', (err) => {
        console.error(`[sidecar] spawn error:`, err.message);
        for (const [id, p] of pending) {
            pending.delete(id);
            p.reject(new Error(`Sidecar failed to start: ${err.message}`));
        }
    });
}

function callSidecar(method, params = {}) {
    return new Promise((resolve, reject) => {
        if (!sidecar || sidecar.killed) {
            reject(new Error('Sidecar not running. Check Python venv setup.'));
            return;
        }
        const id = nextId++;
        pending.set(id, { resolve, reject });
        try {
            sidecar.stdin.write(JSON.stringify({ id, method, params }) + '\n');
        } catch (e) {
            pending.delete(id);
            reject(new Error('Sidecar pipe broken — process likely crashed. Check venv setup.'));
            return;
        }
        setTimeout(() => {
            if (pending.delete(id)) reject(new Error('Sidecar timed out'));
        }, 10 * 60 * 1000);
    });
}

// ── Window ────────────────────────────────────────────────────────────────────

function createWindow() {
    mainWindow = new BrowserWindow({
        width: 1200,
        height: 820,
        minWidth: 800,
        minHeight: 600,
        webPreferences: {
            preload: path.join(__dirname, 'preload.js'),
            contextIsolation: true,
            nodeIntegration: false,
        },
        titleBarStyle: process.platform === 'darwin' ? 'hiddenInset' : 'default',
    });

    mainWindow.loadFile(path.join(__dirname, '..', 'frontend', 'index.html'));
}

// ── IPC handlers ──────────────────────────────────────────────────────────────

ipcMain.handle('select-file', async () => {
    const { filePaths, canceled } = await dialog.showOpenDialog(mainWindow, {
        properties: ['openFile', 'multiSelections'],
        filters: [{ name: 'Tai lieu', extensions: ['pdf', 'png', 'jpg', 'jpeg', 'docx', 'xlsx', 'xls', 'csv', 'pptx'] }],
    });
    if (canceled || !filePaths.length) return null;
    const fs = require('fs');
    return filePaths.map(fp => {
        const { size } = fs.statSync(fp);
        return { path: fp, name: path.basename(fp), size };
    });
});

ipcMain.handle('select-folder', async () => {
    const { filePaths, canceled } = await dialog.showOpenDialog(mainWindow, {
        properties: ['openDirectory'],
    });
    if (canceled || !filePaths.length) return null;
    const fs = require('fs');
    const dir = filePaths[0];
    const allowed = ['.pdf', '.png', '.jpg', '.jpeg', '.docx', '.xlsx', '.xls', '.csv', '.pptx'];
    const files = [];
    try {
        for (const name of fs.readdirSync(dir)) {
            const ext = path.extname(name).toLowerCase();
            if (!allowed.includes(ext)) continue;
            const fp = path.join(dir, name);
            try { files.push({ path: fp, name, size: fs.statSync(fp).size }); } catch {}
        }
    } catch {}
    return { dir, files };
});

ipcMain.handle('refresh-folder', async (_e, dirPath) => {
    const fs = require('fs');
    const allowed = ['.pdf', '.png', '.jpg', '.jpeg', '.docx', '.xlsx', '.xls', '.csv', '.pptx'];
    const files = [];
    try {
        for (const name of fs.readdirSync(dirPath)) {
            const ext = path.extname(name).toLowerCase();
            if (!allowed.includes(ext)) continue;
            const fp = path.join(dirPath, name);
            try { files.push({ path: fp, name, size: fs.statSync(fp).size }); } catch {}
        }
    } catch {}
    return { dir: dirPath, files };
});

// ── Generic API bridge ────────────────────────────────────────────────────────
//
// callApi(method, params) → JSON-RPC to sidecar.
// Any method added to backend/api.py is instantly callable from the frontend
// without Electron changes.
// ──────────────────────────────────────────────────────────────────────────────

ipcMain.handle('call-api', (_e, method, params) =>
    callSidecar(method, params || {})
);

// ── OCR ───────────────────────────────────────────────────────────────────────

ipcMain.handle('ocr', (_e, filePath) =>
    callSidecar('ocr', { file_path: filePath })
);

ipcMain.handle('export-docx', async (_e, pagesJson) => {
    const { filePath, canceled } = await dialog.showSaveDialog(mainWindow, {
        defaultPath: 'VietAIReader_output.docx',
        filters: [{ name: 'Word Document', extensions: ['docx'] }],
    });
    if (canceled || !filePath) return { success: false };
    return callSidecar('export_docx', { pages_json: pagesJson, save_path: filePath });
});

// ── Chat (with streaming) ─────────────────────────────────────────────────────

ipcMain.handle('chat', (_e, messages, context, mode, conv_id) =>
    callSidecar('chat', { messages, context, mode, conv_id })
);

// ── Monitor window ────────────────────────────────────────────────────────────

let monitorWindow = null;
let _prevCpus = null;

function _cpuPercent() {
    const cpus = os.cpus();
    if (!_prevCpus) { _prevCpus = cpus; return 0; }
    let idle = 0, total = 0;
    for (let i = 0; i < cpus.length; i++) {
        for (const [k, v] of Object.entries(cpus[i].times)) {
            total += v - (_prevCpus[i].times[k] || 0);
        }
        idle += cpus[i].times.idle - _prevCpus[i].times.idle;
    }
    _prevCpus = cpus;
    return total ? 100 - (100 * idle / total) : 0;
}

let _gpuCache = null;
function _pollGpu() {
    const { execFile } = require('child_process');
    execFile('wmic', ['path', 'Win32_PerfFormattedData_GPUPerformanceCounters_GPUEngine',
        'get', 'UtilizationPercentage', '/format:csv'], (err, stdout) => {
        if (err) { _gpuCache = null; return; }
        const nums = stdout.split('\n').map(l => parseInt(l.split(',').pop())).filter(n => !isNaN(n));
        _gpuCache = nums.length ? Math.max(...nums) : null;
    });
}
setInterval(_pollGpu, 1000);
_pollGpu();

ipcMain.handle('monitor-get-stats', () => {
    const totalMem = os.totalmem();
    const usedMem  = totalMem - os.freemem();
    return {
        cpu:        parseFloat(_cpuPercent().toFixed(2)),
        ram:        parseFloat((usedMem / totalMem * 100).toFixed(2)),
        ramUsedGb:  usedMem  / 1024 ** 3,
        ramTotalGb: totalMem / 1024 ** 3,
        gpu:        _gpuCache,
    };
});

function openMonitor() {
    if (monitorWindow && !monitorWindow.isDestroyed()) {
        monitorWindow.focus(); return;
    }
    const { width } = require('electron').screen.getPrimaryDisplay().workAreaSize;
    monitorWindow = new BrowserWindow({
        width: 280, height: 275,
        x: width - 295, y: 20,
        frame: false, transparent: true,
        alwaysOnTop: true, resizable: false, skipTaskbar: true,
        webPreferences: {
            preload: path.join(__dirname, '..', 'monitor', 'preload.js'),
            contextIsolation: true, nodeIntegration: false,
        },
    });
    monitorWindow.loadFile(path.join(__dirname, '..', 'monitor', 'index.html'));
    monitorWindow.on('closed', () => { monitorWindow = null; });
}

// ── App lifecycle ─────────────────────────────────────────────────────────────

app.whenReady().then(() => {
    Menu.setApplicationMenu(null);
    startSidecar();
    createWindow();
    globalShortcut.register('CommandOrControl+Shift+M', openMonitor);
    app.on('activate', () => {
        if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
});

app.on('window-all-closed', () => {
    globalShortcut.unregisterAll();
    if (sidecar) sidecar.kill();
    if (process.platform !== 'darwin') app.quit();
});
