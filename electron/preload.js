'use strict';

const { contextBridge, ipcRenderer, webUtils } = require('electron');

contextBridge.exposeInMainWorld('electronAPI', {
    // File / folder
    selectFile: ()          => ipcRenderer.invoke('select-file'),
    selectFolder: ()        => ipcRenderer.invoke('select-folder'),
    refreshFolder: (dir)    => ipcRenderer.invoke('refresh-folder', dir),
    getPathForFile: (file)  => webUtils.getPathForFile(file),

    // OCR
    ocr:        (filePath)  => ipcRenderer.invoke('ocr', filePath),
    exportDocx: (pagesJson) => ipcRenderer.invoke('export-docx', pagesJson),
    onOcrProgress: (callback) => {
        ipcRenderer.on('ocr-progress', (_event, stage) => callback(stage));
    },

    // Generic API — calls any method in backend/api.py
    callApi: (method, params) => ipcRenderer.invoke('call-api', method, params || {}),

    // Chat (with streaming)
    chat: (messages, context, mode, conv_id) => ipcRenderer.invoke('chat', messages, context, mode, conv_id),
    onChatToken: (callback) => {
        ipcRenderer.on('chat-token', (_event, msg) => callback(msg));
    },
});
