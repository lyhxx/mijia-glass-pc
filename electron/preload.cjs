const { contextBridge, ipcRenderer } = require('electron')

function argValue(prefix) {
  const hit = process.argv.find((item) => item.startsWith(prefix))
  return hit ? hit.slice(prefix.length) : ''
}

const apiBase = argValue('--mijia-api-base=')

contextBridge.exposeInMainWorld('mijiaDesktop', {
  isDesktop: true,
  apiBase,
  platform: process.platform,
  windowControls: {
    minimize: () => ipcRenderer.invoke('window:minimize'),
    toggleMaximize: () => ipcRenderer.invoke('window:toggleMaximize'),
    close: () => ipcRenderer.invoke('window:close'),
    isMaximized: () => ipcRenderer.invoke('window:isMaximized'),
    onMaximizedChange: (callback) => {
      const listener = (_event, value) => callback(Boolean(value))
      ipcRenderer.on('window:maximized', listener)
      return () => ipcRenderer.removeListener('window:maximized', listener)
    },
  },
  app: {
    getInfo: () => ipcRenderer.invoke('app:getInfo'),
    getAutoLaunch: () => ipcRenderer.invoke('app:getAutoLaunch'),
    setAutoLaunch: (enabled) => ipcRenderer.invoke('app:setAutoLaunch', Boolean(enabled)),
    openExternal: (url) => ipcRenderer.invoke('app:openExternal', String(url)),
    onBackendStopped: (callback) => {
      const listener = (_event, info) => callback(info)
      ipcRenderer.on('backend:stopped', listener)
      return () => ipcRenderer.removeListener('backend:stopped', listener)
    },
  },
})
