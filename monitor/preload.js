const { contextBridge, ipcRenderer } = require('electron');
contextBridge.exposeInMainWorld('monitorAPI', {
    getStats: () => ipcRenderer.invoke('monitor-get-stats'),
});
