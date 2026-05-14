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

    // Chatbot
    chatSetDocument: (text)     => ipcRenderer.invoke('chat-set-document', text),
    chat:           (message)   => ipcRenderer.invoke('chat', message),
});
